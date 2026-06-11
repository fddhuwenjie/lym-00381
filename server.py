import inspect
import json
import logging
import os
import time
from flask import Flask, request, jsonify
from flask_sock import Sock

from app.jsonrpc import JsonRpcDispatcher, WebSocketManager
from app.middleware import (
    LoggingMiddleware,
    RateLimitMiddleware,
    SchemaValidatorMiddleware,
)
from app.methods import register_all, set_ws_manager as set_pubsub_ws_manager
from app.methods.pubsub_ops import set_current_ws_connection

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("jsonrpc-server")

app = Flask(__name__)
sock = Sock(app)

dispatcher = JsonRpcDispatcher()
ws_manager = WebSocketManager()
logging_middleware = LoggingMiddleware()
rate_limit_middleware = RateLimitMiddleware(requests_per_second=10, window_seconds=1)
schema_validator = SchemaValidatorMiddleware(dispatcher)

dispatcher.add_middleware(logging_middleware)
dispatcher.add_middleware(rate_limit_middleware)
dispatcher.add_middleware(schema_validator)

register_all(dispatcher, ws_manager=ws_manager)
set_pubsub_ws_manager(ws_manager)


def _get_client_ip():
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "127.0.0.1"


def _get_ws_client_ip(ws_environ):
    forwarded = ws_environ.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return ws_environ.get("REMOTE_ADDR") or "127.0.0.1"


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


@sock.route("/rpc/ws")
def rpc_ws_endpoint(ws):
    client_ip = _get_ws_client_ip(ws.environ)
    logger.info(f"[WS] New WebSocket connection from {client_ip}")
    conn = ws_manager.register(ws, client_ip)
    rate_limit_middleware.set_ip(client_ip)

    try:
        while True:
            try:
                message = ws.receive(timeout=30)
            except Exception:
                break

            if message is None:
                break

            logger.debug(f"[WS] Received from {conn.id}: {message[:200]}")

            try:
                raw_body = message.encode("utf-8") if isinstance(message, str) else message
            except Exception as e:
                logger.warning(f"[WS] Failed to encode message: {e}")
                break

            rate_limit_middleware.set_ip(client_ip)
            set_current_ws_connection(conn)

            try:
                start_time = time.time()
                response, status_code = dispatcher.dispatch(raw_body)
                elapsed = time.time() - start_time

                if response is not None:
                    if not conn.send(response):
                        logger.warning(f"[WS] Failed to send response, connection may be closed")
                        break
                    logger.info(
                        f"[WS] Response sent to {conn.id} in {elapsed:.4f}s, "
                        f"response_id={response.get('id') if isinstance(response, dict) else 'batch'}"
                    )
                else:
                    logger.info(
                        f"[WS] Notification processed for {conn.id} in {elapsed:.4f}s"
                    )
            except Exception as e:
                logger.exception(f"[WS] Error dispatching message: {e}")
                error_resp = {
                    "jsonrpc": "2.0",
                    "error": {
                        "code": -32603,
                        "message": f"Internal error: {str(e)}",
                    },
                    "id": None,
                }
                if not conn.send(error_resp):
                    break
            finally:
                set_current_ws_connection(None)

    except Exception as e:
        logger.warning(f"[WS] Connection error for {conn.id}: {e}")
    finally:
        logger.info(f"[WS] Closing connection {conn.id}")
        set_current_ws_connection(None)
        ws_manager.unregister(conn)


@app.route("/rpc/methods", methods=["GET"])
def list_methods():
    methods = dispatcher.get_method_names()
    return jsonify({"jsonrpc": "2.0", "result": methods, "id": None})


@app.route("/rpc/ws/info", methods=["GET"])
def ws_info():
    return jsonify({
        "jsonrpc": "2.0",
        "result": {
            "connections": ws_manager.get_connection_count(),
            "topics": sorted(list(ws_manager.get_all_topics())),
            "topic_subscribers": {
                topic: ws_manager.get_topic_subscriber_count(topic)
                for topic in ws_manager.get_all_topics()
            },
        },
        "id": None,
    })


@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "ok",
        "service": "jsonrpc-server",
        "ws_connections": ws_manager.get_connection_count(),
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    logger.info(f"Starting JSON-RPC server on port {port}")
    logger.info(f"Registered methods: {dispatcher.get_method_names()}")
    logger.info(f"HTTP endpoint: POST /rpc")
    logger.info(f"WebSocket endpoint: WS /rpc/ws")

    use_reloader = os.environ.get("FLASK_ENV") == "development"
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=use_reloader)
