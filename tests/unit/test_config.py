import pytest
from pydantic import ValidationError

from neuracore.core.config import Settings


@pytest.mark.parametrize(
    "field",
    [
        "ollama_timeout_seconds",
        "inference_queue_max_size",
        "inference_queue_workers",
        "ollama_retry_attempts",
        "ollama_circuit_failure_threshold",
        "ollama_circuit_recovery_seconds",
        "session_max_messages",
        "rate_limit_requests",
        "rate_limit_window_seconds",
        "max_request_body_bytes",
    ],
)
def test_configuracao_recusa_limites_nao_positivos(field: str) -> None:
    with pytest.raises(ValidationError):
        Settings(**{field: 0})
