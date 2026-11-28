"""Proteções HTTP leves para a borda da API."""

import time
from collections import defaultdict, deque


class InMemoryRateLimiter:
    """Limitador por origem com janela deslizante e operação barata."""

    def __init__(self, limit: int, window_seconds: float) -> None:
        if limit < 1 or window_seconds <= 0:
            raise ValueError("Os parâmetros do limitador devem ser positivos")
        self.limit = limit
        self.window_seconds = window_seconds
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, now: float | None = None) -> bool:
        """Retorna se a requisição ainda cabe na janela da origem."""
        current = time.monotonic() if now is None else now
        timestamps = self._requests[key]
        cutoff = current - self.window_seconds
        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()
        if len(timestamps) >= self.limit:
            return False
        timestamps.append(current)
        return True

    def clear(self) -> None:
        """Libera os registros mantidos em memória."""
        self._requests.clear()
