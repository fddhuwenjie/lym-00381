import json
import sys
import os
import time
import threading
import queue
import subprocess
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from websocket import WebSocketApp, create_connection

TEST_PORT = 5001
SERVER_URL = f"ws://127.0.0.1:{TEST_PORT}/rpc/ws"
HTTP_URL = f"http://127.0.0.1:{TEST_PORT}"
TEST_RESULTS = []


def test_case(name, test_fn):
    print(f"\n{'='*60}")
    print(f"TEST: {name}")
    print(f"{'='*60}")
    try:
        ok, msg = test_fn()
        print(f"Result: {'✓ PASS' if ok else '✗ FAIL'} - {msg}")
        TEST_RESULTS.append((name, ok, msg))
        return ok
    except Exception as e:
        print(f"Result: ✗ FAIL - Exception: {e}")
        import traceback
        traceback.print_exc()
        TEST_RESULTS.append((name, False, f"Exception: {e}"))
        return False


def _send_recv(ws, payload, timeout=3):
    ws.send(json.dumps(payload) if isinstance(payload, (dict, list)) else payload)
    start = time.time()
    while time.time() - start < timeout:
        try:
            resp = ws.recv()
            return json.loads(resp)
        except Exception:
            time.sleep(0.05)
    raise TimeoutError("No response received")


def _send(ws, payload):
    ws.send(json.dumps(payload) if isinstance(payload, (dict, list)) else payload)


def test_ws_basic_call():
    ws = create_connection(SERVER_URL, timeout=5)
    try:
        resp = _send_recv(ws, {"jsonrpc": "2.0", "method": "math.add", "params": {"a": 2, "b": 3}, "id": 1})
        if resp.get("jsonrpc") == "2.0" and resp.get("result") == 5 and resp.get("id") == 1:
            return True, "Basic math.add call returned 5"
        return False, f"Unexpected response: {resp}"
    finally:
        ws.close()


def test_ws_position_params():
    ws = create_connection(SERVER_URL, timeout=5)
    try:
        resp = _send_recv(ws, {"jsonrpc": "2.0", "method": "math.sub", "params": [10, 4], "id": 2})
        if resp.get("result") == 6 and resp.get("id") == 2:
            return True, "Position params [10,4] returned 6"
        return False, f"Unexpected response: {resp}"
    finally:
        ws.close()


def test_ws_batch_request():
    ws = create_connection(SERVER_URL, timeout=5)
    try:
        batch = [
            {"jsonrpc": "2.0", "method": "math.add", "params": [1, 2], "id": 10},
            {"jsonrpc": "2.0", "method": "string.upper", "params": {"text": "hello"}},
            {"jsonrpc": "2.0", "method": "math.mul", "params": [3, 4], "id": 20},
        ]
        resp = _send_recv(ws, batch)
        if isinstance(resp, list) and len(resp) == 2:
            ids = sorted([r.get("id") for r in resp])
            results = sorted([r.get("result") for r in resp])
            if ids == [10, 20] and results == [3, 12]:
                return True, f"Batch returned 2 responses (notification filtered), ids={ids}"
        return False, f"Unexpected batch response: {resp}"
    finally:
        ws.close()


def test_ws_notification_no_response():
    ws = create_connection(SERVER_URL, timeout=5)
    try:
        _send(ws, {"jsonrpc": "2.0", "method": "string.upper", "params": {"text": "silent"}})
        time.sleep(0.5)
        ws.settimeout(0.1)
        try:
            resp = ws.recv()
            return False, f"Expected no response for notification, but got: {resp}"
        except Exception:
            return True, "Notification (no id) correctly produced no response"
    finally:
        ws.close()


def test_ws_invalid_json():
    ws = create_connection(SERVER_URL, timeout=5)
    try:
        resp = _send_recv(ws, "not valid json {{{")
        err = resp.get("error", {})
        if err.get("code") == -32700 and resp.get("id") is None:
            return True, "Invalid JSON returned -32700 with id=null"
        return False, f"Unexpected response: {resp}"
    finally:
        ws.close()


def test_ws_method_not_found():
    ws = create_connection(SERVER_URL, timeout=5)
    try:
        resp = _send_recv(ws, {"jsonrpc": "2.0", "method": "nonexistent", "id": 99})
        err = resp.get("error", {})
        if err.get("code") == -32601 and resp.get("id") == 99:
            return True, "Unknown method returned -32601"
        return False, f"Unexpected response: {resp}"
    finally:
        ws.close()


def test_ws_schema_validation():
    ws = create_connection(SERVER_URL, timeout=5)
    try:
        resp = _send_recv(ws, {"jsonrpc": "2.0", "method": "math.add", "params": {"a": "bad", "b": 2}, "id": 1})
        err = resp.get("error", {})
        if err.get("code") == -32602 and "a" in err.get("message", ""):
            return True, "Schema validation caught type error: " + err.get("message", "")
        return False, f"Unexpected response: {resp}"
    finally:
        ws.close()


def test_ws_rate_limit():
    ws = create_connection(SERVER_URL, timeout=5)
    try:
        last_resp = None
        for i in range(11):
            try:
                ws.send(json.dumps({"jsonrpc": "2.0", "method": "math.add", "params": [1, 2], "id": i + 1}))
                last_resp = json.loads(ws.recv())
                print(f"  WS Request {i+1}: code={last_resp.get('error',{}).get('code','OK') if last_resp else 'OK'}")
            except Exception as e:
                print(f"  WS Request {i+1}: error={e}")
        err = last_resp.get("error", {}) if last_resp else {}
        if err.get("code") == -32000:
            return True, "11th WS message rate-limited with -32000"
        return False, f"Expected -32000 on 11th request, got {last_resp}"
    finally:
        ws.close()


def test_ws_subscribe():
    ws = create_connection(SERVER_URL, timeout=5)
    try:
        resp = _send_recv(ws, {"jsonrpc": "2.0", "method": "subscribe", "params": {"topic": "news"}, "id": 1})
        result = resp.get("result", {})
        if result.get("topic") == "news" and result.get("subscribed") == True:
            if "news" in result.get("subscriptions", []):
                return True, f"Subscribed to 'news': {result}"
        return False, f"Unexpected subscribe response: {resp}"
    finally:
        ws.close()


def test_ws_unsubscribe():
    ws = create_connection(SERVER_URL, timeout=5)
    try:
        _send_recv(ws, {"jsonrpc": "2.0", "method": "subscribe", "params": {"topic": "temp"}, "id": 1})
        resp = _send_recv(ws, {"jsonrpc": "2.0", "method": "unsubscribe", "params": {"topic": "temp"}, "id": 2})
        result = resp.get("result", {})
        if result.get("topic") == "temp" and result.get("unsubscribed") == True:
            if "temp" not in result.get("subscriptions", []):
                return True, f"Unsubscribed from 'temp': {result}"
        return False, f"Unexpected unsubscribe response: {resp}"
    finally:
        ws.close()


def test_ws_subscribe_position_params():
    ws = create_connection(SERVER_URL, timeout=5)
    try:
        resp = _send_recv(ws, {"jsonrpc": "2.0", "method": "subscribe", "params": ["alerts"], "id": 1})
        result = resp.get("result", {})
        if result.get("subscribed") == True and "alerts" in result.get("subscriptions", []):
            return True, "Subscribe with position params ['alerts'] works"
        return False, f"Unexpected response: {resp}"
    finally:
        ws.close()


def test_ws_subscribe_http_not_allowed():
    data = json.dumps({"jsonrpc": "2.0", "method": "subscribe", "params": {"topic": "x"}, "id": 1}).encode()
    req = urllib.request.Request(
        HTTP_URL + "/rpc",
        data=data,
        headers={
            "Content-Type": "application/json",
            "X-Forwarded-For": "10.0.0.1",
        },
    )
    resp = urllib.request.urlopen(req)
    body = json.loads(resp.read().decode())
    err = body.get("error", {})
    if err.get("code") == -32602 and "WebSocket" in err.get("message", ""):
        return True, "subscribe via HTTP correctly rejected with -32602"
    return False, f"Expected rejection via HTTP, got: {body}"


def test_ws_broadcast_publish_event():
    sub_a = create_connection(SERVER_URL, timeout=5)
    sub_b = create_connection(SERVER_URL, timeout=5)
    try:
        sub_a.send(json.dumps({"jsonrpc": "2.0", "method": "subscribe", "params": {"topic": "chat"}, "id": 1}))
        resp_a = json.loads(sub_a.recv())
        assert resp_a.get("result", {}).get("subscribed") == True, f"A subscribe failed: {resp_a}"

        sub_b.send(json.dumps({"jsonrpc": "2.0", "method": "subscribe", "params": {"topic": "chat"}, "id": 1}))
        resp_b1 = json.loads(sub_b.recv())
        assert resp_b1.get("result", {}).get("subscribed") == True, f"B subscribe chat failed: {resp_b1}"

        sub_b.send(json.dumps({"jsonrpc": "2.0", "method": "subscribe", "params": {"topic": "news"}, "id": 2}))
        resp_b2 = json.loads(sub_b.recv())
        assert resp_b2.get("result", {}).get("subscribed") == True, f"B subscribe news failed: {resp_b2}"

        time.sleep(0.3)

        publisher = create_connection(SERVER_URL, timeout=5)
        try:
            publisher.send(json.dumps({
                "jsonrpc": "2.0",
                "method": "broadcast.publish",
                "params": {"topic": "chat", "data": {"msg": "hello everyone", "from": "alice"}},
                "id": 50,
            }))
            pub_resp = json.loads(publisher.recv())
            print(f"  Publisher response: {pub_resp}")
            time.sleep(0.5)

            event_a = None
            try:
                sub_a.settimeout(1)
                event_a = json.loads(sub_a.recv())
            except Exception as e:
                print(f"  Sub A recv error: {e}")

            event_b = None
            try:
                sub_b.settimeout(1)
                event_b = json.loads(sub_b.recv())
            except Exception as e:
                print(f"  Sub B recv error: {e}")

            errors = []
            if event_a is None:
                errors.append("Subscriber A did not receive chat event")
            elif event_a.get("method") != "event" or event_a.get("params", {}).get("topic") != "chat":
                errors.append(f"Subscriber A got wrong event: {event_a}")
            elif event_a.get("params", {}).get("data", {}).get("msg") != "hello everyone":
                errors.append(f"Subscriber A got wrong data: {event_a}")

            if event_b is None:
                errors.append("Subscriber B did not receive chat event")
            elif event_b.get("method") != "event" or event_b.get("params", {}).get("topic") != "chat":
                errors.append(f"Subscriber B got wrong event: {event_b}")

            pub_result = pub_resp.get("result", {})
            if pub_result.get("topic") != "chat" or pub_result.get("delivered") < 2:
                errors.append(f"Publisher got wrong result: {pub_resp}")

            if errors:
                return False, "; ".join(errors)
            return True, f"Broadcast to 'chat' delivered to {pub_result.get('delivered')} subscribers, events received correctly"
        finally:
            publisher.close()
    finally:
        sub_a.close()
        sub_b.close()


def test_ws_sender_excluded_from_broadcast():
    messages = queue.Queue()

    def on_message(ws, message):
        messages.put(json.loads(message))

    ws = WebSocketApp(
        SERVER_URL,
        on_message=on_message,
        on_error=lambda ws, e: None,
        on_close=lambda ws, *a: None,
    )

    def on_open(ws):
        ws.send(json.dumps({"jsonrpc": "2.0", "method": "subscribe", "params": {"topic": "self"}, "id": 1}))

    ws.on_open = on_open
    t = threading.Thread(target=ws.run_forever, daemon=True)
    t.start()
    time.sleep(0.5)

    while not messages.empty():
        messages.get_nowait()

    ws_other = create_connection(SERVER_URL, timeout=5)
    try:
        ws_other.send(json.dumps({
            "jsonrpc": "2.0",
            "method": "subscribe",
            "params": {"topic": "self"},
            "id": 10,
        }))
        _ = ws_other.recv()
        ws_other.send(json.dumps({
            "jsonrpc": "2.0",
            "method": "broadcast.publish",
            "params": {"topic": "self", "data": "should not receive self"},
            "id": 11,
        }))
        pub_resp = json.loads(ws_other.recv())
        time.sleep(0.5)

        other_messages = []
        while True:
            try:
                ws_other.settimeout(0.1)
                other_messages.append(json.loads(ws_other.recv()))
            except Exception:
                break

        ws.close()
        delivered_count = pub_resp.get("result", {}).get("delivered", 0)
        if delivered_count >= 1:
            self_event_received = any(
                m.get("method") == "event" and m.get("params", {}).get("topic") == "self"
                for m in other_messages
            )
            if not self_event_received:
                return True, f"Sender correctly excluded from own broadcast (delivered={delivered_count}, sender got {len(other_messages)} non-self messages)"
            return False, "Sender incorrectly received their own broadcast"
        return False, f"Expected at least 1 delivery, got {pub_resp}"
    finally:
        ws_other.close()


def test_ws_multiple_calls_concurrent():
    ws = create_connection(SERVER_URL, timeout=5)
    try:
        for i in range(5):
            _send(ws, {"jsonrpc": "2.0", "method": "math.add", "params": [i, i], "id": i + 100})

        responses = {}
        for _ in range(5):
            resp = json.loads(ws.recv())
            responses[resp.get("id")] = resp

        expected = {100 + i: 2 * i for i in range(5)}
        actual = {rid: r.get("result") for rid, r in responses.items()}
        if expected == actual:
            return True, f"5 concurrent calls returned correct results by id: {actual}"
        return False, f"Expected {expected}, got {actual}"
    finally:
        ws.close()


def run_all_tests():
    print("=" * 60)
    print("Starting server for WebSocket integration tests...")
    print("=" * 60)

    server_proc = subprocess.Popen(
        [sys.executable, "server.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        cwd=os.path.dirname(os.path.abspath(__file__)),
        env={**os.environ, "PYTHONUNBUFFERED": "1", "PORT": str(TEST_PORT)},
    )

    server_url = HTTP_URL + "/health"
    started = False
    for i in range(30):
        try:
            resp = urllib.request.urlopen(server_url, timeout=1)
            if resp.status == 200:
                started = True
                break
        except Exception:
            pass
        time.sleep(0.5)

    if not started:
        print("ERROR: Server failed to start!")
        try:
            out, _ = server_proc.communicate(timeout=2)
            print(out.decode())
        except Exception:
            server_proc.kill()
        return False

    print("Server started successfully!")
    print("Available methods:", json.loads(urllib.request.urlopen(HTTP_URL + "/rpc/methods").read().decode()).get("result"))

    try:
        test_case("1. WS basic math.add call via WS", test_ws_basic_call)
        test_case("2. WS position params math.sub [10,4]", test_ws_position_params)
        test_case("3. WS batch request (with notification)", test_ws_batch_request)
        test_case("4. WS notification (no id) -> no response", test_ws_notification_no_response)
        test_case("5. WS invalid JSON -> parse error", test_ws_invalid_json)
        test_case("6. WS method not found -> -32601", test_ws_method_not_found)
        test_case("7. WS schema validation (bad type)", test_ws_schema_validation)
        test_case("8. WS rate limit (11 msgs in 1s)", test_ws_rate_limit)
        time.sleep(1.5)
        test_case("9. WS subscribe to topic", test_ws_subscribe)
        test_case("10. WS unsubscribe from topic", test_ws_unsubscribe)
        test_case("11. WS subscribe with position params", test_ws_subscribe_position_params)
        time.sleep(1.5)
        test_case("12. subscribe via HTTP rejected (WS-only)", test_ws_subscribe_http_not_allowed)
        time.sleep(1.5)
        test_case("13. WS broadcast.publish delivers events to subscribers", test_ws_broadcast_publish_event)
        time.sleep(1.5)
        test_case("14. WS sender excluded from own broadcast", test_ws_sender_excluded_from_broadcast)
        time.sleep(1.5)
        test_case("15. WS multiple concurrent calls (async by id)", test_ws_multiple_calls_concurrent)

    finally:
        print("\n" + "=" * 60)
        print("Shutting down server...")
        server_proc.terminate()
        try:
            server_proc.wait(timeout=5)
        except Exception:
            server_proc.kill()

    print("\n" + "=" * 60)
    passed = sum(1 for _, ok, _ in TEST_RESULTS if ok)
    total = len(TEST_RESULTS)
    print(f"FINAL RESULT: {passed}/{total} tests passed")
    print("=" * 60)
    for name, ok, msg in TEST_RESULTS:
        status = "PASS" if ok else "FAIL"
        print(f"  [{status}] {name}")
    print("=" * 60)

    return passed == total


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
