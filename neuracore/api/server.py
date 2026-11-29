"""Factory da aplicação FastAPI."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from neuracore.api.routes import create_router
from neuracore.api.security import InMemoryRateLimiter
from neuracore.core.config import Settings
from neuracore.inference.engine import InferenceEngine, create_default_engine
from neuracore.inference.sessions import SessionStore, SQLiteSessionStore
from neuracore.monitoring.metrics import security_rejections
from neuracore.queue.engine import InferenceQueue


def create_app(
    engine: InferenceEngine | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    """Cria a aplicação com dependências explícitas e configuração padrão."""
    runtime_settings = settings or Settings()
    runtime_engine = engine or create_default_engine(runtime_settings)
    inference_queue = InferenceQueue(
        runtime_engine,
        max_size=runtime_settings.inference_queue_max_size,
        workers=runtime_settings.inference_queue_workers,
    )
    session_store: SessionStore = (
        SQLiteSessionStore(
            runtime_settings.session_database_path,
            max_messages=runtime_settings.session_max_messages,
        )
        if runtime_settings.session_database_path
        else SessionStore(max_messages=runtime_settings.session_max_messages)
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await inference_queue.start()
        try:
            yield
        finally:
            await inference_queue.stop()
            await runtime_engine.close()
            session_store.close()

    application = FastAPI(title="NeuraCore", version="0.1.0", lifespan=lifespan)
    rate_limiter = InMemoryRateLimiter(
        runtime_settings.rate_limit_requests,
        runtime_settings.rate_limit_window_seconds,
    )

    @application.middleware("http")
    async def request_id_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        def rejected_response(status_code: int, detail: str, **headers: str) -> JSONResponse:
            response = JSONResponse(status_code=status_code, content={"detail": detail})
            response.headers.update(headers)
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers["Cache-Control"] = "no-store"
            return response

        candidate = request.headers.get("X-Request-ID", "")
        request_id = (
            candidate if len(candidate) <= 128 and candidate.isprintable() else str(uuid4())
        )
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                body_size = int(content_length)
            except ValueError:
                body_size = runtime_settings.max_request_body_bytes + 1
            if body_size > runtime_settings.max_request_body_bytes:
                security_rejections.labels(reason="corpo_excessivo").inc()
                return rejected_response(
                    413,
                    "Corpo da requisição excede o limite permitido",
                )
        client_key = request.client.host if request.client is not None else "desconhecido"
        if not rate_limiter.allow(client_key):
            security_rejections.labels(reason="taxa_excedida").inc()
            return rejected_response(
                429,
                "Limite de requisições excedido",
                **{"Retry-After": str(int(runtime_settings.rate_limit_window_seconds))},
            )
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    application.include_router(
        create_router(
            runtime_engine,
            inference_queue=inference_queue,
            session_store=session_store,
            api_key=runtime_settings.api_key,
        )
    )
    return application


app = create_app()
