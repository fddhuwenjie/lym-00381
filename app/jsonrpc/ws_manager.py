import json
import logging
import uuid
from threading import Lock
from typing import Any, Callable, Dict, Optional, Set

logger = logging.getLogger(__name__)


class WsConnection:
    def __init__(self, ws, client_ip: str):
        self.id: str = str(uuid.uuid4())
        self.ws = ws
        self.client_ip: str = client_ip
        self.subscriptions: Set[str] = set()
        self._send_lock = Lock()
        self._alive = True

    def send(self, message: dict) -> bool:
        if not self._alive:
            return False
        try:
            with self._send_lock:
                self.ws.send(json.dumps(message, ensure_ascii=False))
            return True
        except Exception as e:
            logger.warning(f"[WS] Failed to send to connection {self.id}: {e}")
            self._alive = False
            return False

    def close(self):
        self._alive = False
        self.subscriptions.clear()
        try:
            self.ws.close()
        except Exception:
            pass


class WebSocketManager:
    def __init__(self):
        self._connections: Dict[str, WsConnection] = {}
        self._topic_subscribers: Dict[str, Set[str]] = {}
        self._lock = Lock()

    def register(self, ws, client_ip: str) -> WsConnection:
        conn = WsConnection(ws, client_ip)
        with self._lock:
            self._connections[conn.id] = conn
        logger.info(f"[WS] Connection registered: {conn.id} from {client_ip}")
        return conn

    def unregister(self, conn: WsConnection):
        with self._lock:
            for topic in list(conn.subscriptions):
                self._remove_subscription_unlocked(conn, topic)
            if conn.id in self._connections:
                del self._connections[conn.id]
        conn.close()
        logger.info(f"[WS] Connection unregistered: {conn.id}")

    def subscribe(self, conn: WsConnection, topic: str) -> bool:
        with self._lock:
            if topic in conn.subscriptions:
                return False
            conn.subscriptions.add(topic)
            if topic not in self._topic_subscribers:
                self._topic_subscribers[topic] = set()
            self._topic_subscribers[topic].add(conn.id)
        logger.info(f"[WS] Connection {conn.id} subscribed to topic: {topic}")
        return True

    def unsubscribe(self, conn: WsConnection, topic: str) -> bool:
        with self._lock:
            return self._remove_subscription_unlocked(conn, topic)

    def _remove_subscription_unlocked(self, conn: WsConnection, topic: str) -> bool:
        if topic not in conn.subscriptions:
            return False
        conn.subscriptions.discard(topic)
        if topic in self._topic_subscribers:
            self._topic_subscribers[topic].discard(conn.id)
            if not self._topic_subscribers[topic]:
                del self._topic_subscribers[topic]
        logger.info(f"[WS] Connection {conn.id} unsubscribed from topic: {topic}")
        return True

    def get_subscriptions(self, conn: WsConnection) -> Set[str]:
        return set(conn.subscriptions)

    def publish(self, topic: str, data: Any, sender_id: Optional[str] = None) -> int:
        event_message = {
            "jsonrpc": "2.0",
            "method": "event",
            "params": {
                "topic": topic,
                "data": data,
            },
        }
        count = 0
        with self._lock:
            subscriber_ids = set(self._topic_subscribers.get(topic, set()))
        for conn_id in subscriber_ids:
            if sender_id is not None and conn_id == sender_id:
                continue
            conn = self._connections.get(conn_id)
            if conn is None:
                continue
            if conn.send(event_message):
                count += 1
        logger.info(f"[WS] Published event to topic '{topic}': {count} subscribers")
        return count

    def get_connection_count(self) -> int:
        with self._lock:
            return len(self._connections)

    def get_topic_subscriber_count(self, topic: str) -> int:
        with self._lock:
            return len(self._topic_subscribers.get(topic, set()))

    def get_all_topics(self) -> Set[str]:
        with self._lock:
            return set(self._topic_subscribers.keys())
