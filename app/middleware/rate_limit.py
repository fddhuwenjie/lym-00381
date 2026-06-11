import time
from collections import defaultdict
from threading import Lock

from ..jsonrpc.errors import RateLimitError
from ..jsonrpc.models import JsonRpcResponse


class RateLimitMiddleware:
    def __init__(self, requests_per_second: int = 10, window_seconds: int = 1):
        self.requests_per_second = requests_per_second
        self.window_seconds = window_seconds
        self._requests = defaultdict(list)
        self._lock = Lock()

    def set_ip(self, ip: str):
        self._current_ip = ip

    def __call__(self, request, dispatcher):
        ip = getattr(self, "_current_ip", "unknown")
        now = time.time()
        window_start = now - self.window_seconds

        with self._lock:
            timestamps = self._requests[ip]
            timestamps = [t for t in timestamps if t > window_start]
            timestamps.append(now)
            self._requests[ip] = timestamps

            if len(timestamps) > self.requests_per_second:
                error = RateLimitError(
                    f"Rate limit exceeded: max {self.requests_per_second} "
                    f"requests per {self.window_seconds} second(s)"
                )
                return JsonRpcResponse.failure(error.to_dict(), id=request.id)

        return None
