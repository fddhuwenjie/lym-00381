import logging
import time

logger = logging.getLogger(__name__)


class LoggingMiddleware:
    def __init__(self, level: int = logging.INFO):
        self.level = level

    def __call__(self, request, dispatcher):
        start_time = time.time()
        logger.log(
            self.level,
            f"[JSON-RPC] method={request.method} "
            f"id={request.id} "
            f"params={request.params} "
            f"is_notification={request.is_notification}",
        )
        request._start_time = start_time
        return None

    @staticmethod
    def log_response(request, response, elapsed: float):
        if request.is_notification:
            logger.info(
                f"[JSON-RPC] notification completed method={request.method} "
                f"elapsed={elapsed:.4f}s"
            )
        elif response and response.error:
            logger.warning(
                f"[JSON-RPC] error method={request.method} "
                f"id={request.id} "
                f"error={response.error} "
                f"elapsed={elapsed:.4f}s"
            )
        else:
            logger.info(
                f"[JSON-RPC] success method={request.method} "
                f"id={request.id} "
                f"elapsed={elapsed:.4f}s"
            )
