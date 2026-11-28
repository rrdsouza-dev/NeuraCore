"""Modelos de entrada e saída da inferência."""

from pydantic import BaseModel, Field

from neuracore.queue.policies import Priority


class InferenceRequest(BaseModel):
    """Solicitação mínima para geração de texto."""

    prompt: str = Field(
        min_length=1,
        max_length=100_000,
        description="Texto enviado ao modelo, limitado para proteger memória e latência.",
    )
    model: str = Field(min_length=1, max_length=200)
    priority: Priority = Priority.NORMAL
    session_id: str | None = None


class InferenceResponse(BaseModel):
    """Resposta normalizada de um backend."""

    model: str
    text: str
