import time
from collections import defaultdict, deque
from threading import Lock

from app.config import get_settings
from app.errors import AppError


class LoginLimiter:
    """In-memory failed-login throttle per username (resets on server restart)."""

    def __init__(self):
        self._fails: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def _purge(self, key: str, now: float) -> deque:
        q = self._fails[key]
        window = get_settings().login_lockout_seconds
        while q and now - q[0] > window:
            q.popleft()
        return q

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self._lock:
            q = self._purge(key, now)
            if len(q) >= get_settings().login_max_failures:
                minutes = int((get_settings().login_lockout_seconds - (now - q[0])) // 60) + 1
                raise AppError(429, f"Too many failed attempts. Try again in about {minutes} minute(s).")

    def record_failure(self, key: str) -> None:
        with self._lock:
            self._fails[key].append(time.monotonic())

    def reset(self, key: str) -> None:
        with self._lock:
            self._fails.pop(key, None)

    def reset_all(self) -> None:
        with self._lock:
            self._fails.clear()


limiter = LoginLimiter()
