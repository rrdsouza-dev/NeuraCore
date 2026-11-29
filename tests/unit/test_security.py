from fastapi.testclient import TestClient

from neuracore.api.security import InMemoryRateLimiter
from neuracore.api.server import create_app
from neuracore.backends.base import InferenceBackend
from neuracore.core.config import Settings
from neuracore.inference.engine import InferenceEngine


class BackendDeTeste(InferenceBackend):
    async def generate(self, prompt: str, *, model: str) -> str:
        return prompt


def test_limitador_respeita_janela_e_expira_registros() -> None:
    limiter = InMemoryRateLimiter(limit=2, window_seconds=10)

    assert limiter.allow("cliente", now=0)
    assert limiter.allow("cliente", now=1)
    assert not limiter.allow("cliente", now=2)
    assert limiter.allow("cliente", now=10)


def test_api_aplica_limite_e_cabecalhos_de_seguranca() -> None:
    app = create_app(
        InferenceEngine(BackendDeTeste()),
        settings=Settings(rate_limit_requests=1, rate_limit_window_seconds=60),
    )
    with TestClient(app) as client:
        first = client.get("/health")
        second = client.get("/health")

    assert first.status_code == 200
    assert first.headers["X-Content-Type-Options"] == "nosniff"
    assert first.headers["X-Frame-Options"] == "DENY"
    assert second.status_code == 429
    assert second.headers["Retry-After"] == "60"
    assert second.headers["X-Content-Type-Options"] == "nosniff"


def test_request_id_invalido_e_substituido() -> None:
    with TestClient(create_app(InferenceEngine(BackendDeTeste()))) as client:
        response = client.get("/health", headers={"X-Request-ID": "x\nperigoso"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] != "x\nperigoso"


def test_api_recusa_corpo_acima_do_limite_antes_do_parse() -> None:
    app = create_app(
        InferenceEngine(BackendDeTeste()),
        settings=Settings(max_request_body_bytes=32),
    )
    with TestClient(app) as client:
        response = client.post(
            "/v1/inference",
            content='{"model":"teste","prompt":"Olá"}',
            headers={"Content-Length": "33", "Content-Type": "application/json"},
        )

    assert response.status_code == 413
