import threading
from typing import Optional

from ..jsonrpc.errors import InvalidParamsError

_ws_manager = None
_current_ws_connection = threading.local()

TOPIC_PARAM_SCHEMA = {
    "oneOf": [
        {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "minLength": 1},
            },
            "required": ["topic"],
            "additionalProperties": False,
        },
        {
            "type": "array",
            "minItems": 1,
            "maxItems": 1,
            "items": {"type": "string", "minLength": 1},
        },
    ]
}

BROADCAST_SCHEMA = {
    "oneOf": [
        {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "minLength": 1},
                "data": {},
            },
            "required": ["topic", "data"],
            "additionalProperties": False,
        },
        {
            "type": "array",
            "minItems": 2,
            "maxItems": 2,
            "prefixItems": [
                {"type": "string", "minLength": 1},
                {},
            ],
        },
    ]
}


def set_ws_manager(ws_manager):
    global _ws_manager
    _ws_manager = ws_manager


def set_current_ws_connection(conn):
    _current_ws_connection.value = conn


def get_current_ws_connection():
    return getattr(_current_ws_connection, "value", None)


def _get_topic(args, kwargs) -> str:
    if "topic" in kwargs:
        return kwargs["topic"]
    if args and isinstance(args[0], str):
        return args[0]
    raise InvalidParamsError("topic is required")


def _get_topic_and_data(args, kwargs):
    topic = None
    data = None
    if "topic" in kwargs or "data" in kwargs:
        topic = kwargs.get("topic")
        data = kwargs.get("data")
    elif args:
        if len(args) >= 1:
            topic = args[0]
        if len(args) >= 2:
            data = args[1]
    if not topic:
        raise InvalidParamsError("topic is required")
    if data is None and "data" not in kwargs and len(args) < 2:
        raise InvalidParamsError("data is required")
    return topic, data


def _ensure_ws_context() -> object:
    conn = get_current_ws_connection()
    if conn is None:
        raise InvalidParamsError("This method is only available via WebSocket connection")
    if _ws_manager is None:
        raise InvalidParamsError("WebSocket manager not initialized")
    return conn


def register(dispatcher):
    @dispatcher.method("subscribe", schema=TOPIC_PARAM_SCHEMA)
    def subscribe(*args, **kwargs):
        conn = _ensure_ws_context()
        topic = _get_topic(args, kwargs)
        added = _ws_manager.subscribe(conn, topic)
        return {
            "topic": topic,
            "subscribed": added,
            "subscriptions": sorted(list(_ws_manager.get_subscriptions(conn))),
        }

    @dispatcher.method("unsubscribe", schema=TOPIC_PARAM_SCHEMA)
    def unsubscribe(*args, **kwargs):
        conn = _ensure_ws_context()
        topic = _get_topic(args, kwargs)
        removed = _ws_manager.unsubscribe(conn, topic)
        return {
            "topic": topic,
            "unsubscribed": removed,
            "subscriptions": sorted(list(_ws_manager.get_subscriptions(conn))),
        }

    @dispatcher.method("broadcast.publish", schema=BROADCAST_SCHEMA)
    def broadcast_publish(*args, **kwargs):
        if _ws_manager is None:
            raise InvalidParamsError("WebSocket manager not initialized")
        topic, data = _get_topic_and_data(args, kwargs)
        conn = get_current_ws_connection()
        sender_id = conn.id if conn is not None else None
        count = _ws_manager.publish(topic, data, sender_id=sender_id)
        return {
            "topic": topic,
            "delivered": count,
        }
