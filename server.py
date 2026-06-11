import inspect
import logging
import time
from flask import Flask, request, jsonify

from app.jsonrpc import JsonRpcDispatcher
from app.middleware import (
    LoggingMiddleware,
    RateLimitMiddleware,
    SchemaValidatorMiddleware,
)
from app.methods import register_all

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("jsonrpc-server")

app = Flask(__name__)

dispatcher = JsonRpcDispatcher()
logging_middleware = LoggingMiddleware()
rate_limit_middleware = RateLimitMiddleware(requests_per_second=10, window_seconds=1)
schema_validator = SchemaValidatorMiddleware(dispatcher)

dispatcher.add_middleware(logging_middleware)
dispatcher.add_middleware(rate_limit_middleware)
dispatcher.add_middleware(schema_validator)

register_all(dispatcher)


def _get_client_ip():
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "127.0.0.1"


@app.route("/rpc", methods=["POST"])
def rpc_endpoint():
    rate_limit_middleware.set_ip(_get_client_ip())

    raw_body = request.get_data()
    logger.debug(f"Received request body: {raw_body}")

    response, status_code = dispatcher.dispatch(raw_body)

    if response is None:
        return ("", 204)

    elapsed = 0
    if hasattr(request, "_start_time"):
        elapsed = time.time() - request._start_time

    logger.info(f"Request processed in {elapsed:.4f}s")
    return jsonify(response), status_code


@app.route("/rpc/methods", methods=["GET"])
def list_methods():
    methods = dispatcher.get_method_names()
    return jsonify({"jsonrpc": "2.0", "result": methods, "id": None})


@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "ok", "service": "jsonrpc-server"})


if __name__ == "__main__":
    port = int(__import__("os").environ.get("PORT", 5000))
    logger.info(f"Starting JSON-RPC server on port {port}")
    logger.info(f"Registered methods: {dispatcher.get_method_names()}")
    app.run(host="0.0.0.0", port=port, debug=False)
