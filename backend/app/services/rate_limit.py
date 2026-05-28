"""Простой in-memory Rate Limiter (без зависимостей)."""
import time
from collections import defaultdict, deque
from fastapi import HTTPException, Request

_BUCKETS: dict[str, deque] = defaultdict(deque)


def rate_limit(key: str, max_requests: int, window_seconds: int) -> None:
    now = time.time()
    q = _BUCKETS[key]
    # очищаем старые
    while q and q[0] < now - window_seconds:
        q.popleft()
    if len(q) >= max_requests:
        raise HTTPException(status_code=429, detail="Слишком много запросов. Попробуйте позже.")
    q.append(now)


def limiter(max_requests: int = 60, window_seconds: int = 60, prefix: str = "global"):
    """Dependency-фабрика для FastAPI."""
    def dep(request: Request):
        client_ip = request.client.host if request.client else "unknown"
        key = f"{prefix}:{client_ip}"
        rate_limit(key, max_requests, window_seconds)
    return dep
