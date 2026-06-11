import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.jsonrpc import JsonRpcDispatcher
from app.middleware import (
    LoggingMiddleware,
    RateLimitMiddleware,
    SchemaValidatorMiddleware,
)
from app.methods import register_all


def test_case(name, payload_str, expected_check=None):
    print(f"\n{'='*60}")
    print(f"TEST: {name}")
    print(f"{'='*60}")
    print(f"Request: {payload_str}")

    raw = payload_str.encode("utf-8")
    response, status = dispatcher.dispatch(raw)

    if response is None:
        print(f"Response: HTTP {status} (No Content)")
    else:
        print(f"Response: HTTP {status}")
        print(json.dumps(response, ensure_ascii=False, indent=2))

    if expected_check:
        ok, msg = expected_check(response, status)
        print(f"Result: {'✓ PASS' if ok else '✗ FAIL'} - {msg}")
        return ok
    return True


def run_tests():
    global dispatcher

    dispatcher = JsonRpcDispatcher()
    logging_mw = LoggingMiddleware()
    rate_limit_mw = RateLimitMiddleware(requests_per_second=10, window_seconds=1)
    schema_validator = SchemaValidatorMiddleware(dispatcher)

    dispatcher.add_middleware(logging_mw)
    dispatcher.add_middleware(rate_limit_mw)
    dispatcher.add_middleware(schema_validator)

    register_all(dispatcher)

    print("Available methods:", dispatcher.get_method_names())

    results = []

    def check_math_add(resp, status):
        if resp and resp.get("result") == 3:
            return True, "math.add({a:1,b:2}) returned 3"
        return False, f"Expected result=3, got {resp}"

    rate_limit_mw.set_ip("ip-math-add")
    results.append(test_case(
        "1. math.add({a:1,b:2}) -> 3",
        '{"jsonrpc":"2.0","method":"math.add","params":{"a":1,"b":2},"id":1}',
        check_math_add,
    ))

    def check_batch(resp, status):
        if isinstance(resp, list) and len(resp) == 3:
            ids = sorted([r.get("id") for r in resp])
            if ids == [1, 2, 4]:
                return True, f"Batch returned 3 responses (notification filtered), ids={ids}"
        return False, f"Expected 3 responses, got {len(resp) if isinstance(resp, list) else 'not a list'}"

    rate_limit_mw.set_ip("ip-batch")
    results.append(test_case(
        "2. Batch [add, sub, notify, mul] -> 3 responses",
        '''[
            {"jsonrpc":"2.0","method":"math.add","params":[1,2],"id":1},
            {"jsonrpc":"2.0","method":"math.sub","params":[10,3],"id":2},
            {"jsonrpc":"2.0","method":"string.upper","params":{"text":"notify"}},
            {"jsonrpc":"2.0","method":"math.mul","params":[4,5],"id":4}
        ]''',
        check_batch,
    ))

    def check_method_not_found(resp, status):
        if resp and resp.get("error", {}).get("code") == -32601:
            return True, "Unknown method returned -32601"
        return False, f"Expected code=-32601, got {resp}"

    rate_limit_mw.set_ip("ip-notfound")
    results.append(test_case(
        "3. Unknown method -> -32601",
        '{"jsonrpc":"2.0","method":"unknown","id":1}',
        check_method_not_found,
    ))

    def check_invalid_params(resp, status):
        err = resp.get("error", {}) if resp else {}
        if err.get("code") == -32602 and "a" in err.get("message", ""):
            return True, f"Invalid params returned -32602 with field info: {err.get('message')}"
        return False, f"Expected code=-32602 with field info, got {resp}"

    rate_limit_mw.set_ip("ip-invalidparams")
    results.append(test_case(
        "4. Params type error -> -32602 with field description",
        '{"jsonrpc":"2.0","method":"math.add","params":{"a":"not_number","b":2},"id":1}',
        check_invalid_params,
    ))

    def check_notification(resp, status):
        if resp is None and status == 204:
            return True, "Notification returned 204 No Content"
        return False, f"Expected None + 204, got {resp}, status={status}"

    rate_limit_mw.set_ip("ip-notify")
    results.append(test_case(
        "5. Notification (no id) -> no response",
        '{"jsonrpc":"2.0","method":"string.upper","params":{"text":"hello"}}',
        check_notification,
    ))

    def check_parse_error(resp, status):
        err = resp.get("error", {}) if resp else {}
        if err.get("code") == -32700 and resp.get("id") is None:
            return True, "Parse error returned -32700 with id=null"
        return False, f"Expected code=-32700 id=null, got {resp}"

    rate_limit_mw.set_ip("ip-parse")
    results.append(test_case(
        "6. Invalid JSON -> -32700 id=null",
        'not valid json {{{',
        check_parse_error,
    ))

    def check_position_params(resp, status):
        if resp and resp.get("result") == 5:
            return True, "Position params [2,3] work correctly"
        return False, f"Expected result=5, got {resp}"

    rate_limit_mw.set_ip("ip-pos")
    results.append(test_case(
        "7. Position params math.add([2,3]) -> 5",
        '{"jsonrpc":"2.0","method":"math.add","params":[2,3],"id":1}',
        check_position_params,
    ))

    def check_user_crud(resp, status):
        if resp and resp.get("result", {}).get("id") == 1:
            return True, f"User created: {resp.get('result')}"
        return False, f"Expected user with id=1, got {resp}"

    rate_limit_mw.set_ip("ip-user")
    results.append(test_case(
        "8. user.create -> CRUD works",
        '{"jsonrpc":"2.0","method":"user.create","params":{"name":"Test","email":"test@test.com","age":20},"id":1}',
        check_user_crud,
    ))

    def check_fs_traversal(resp, status):
        err = resp.get("error", {}) if resp else {}
        if err.get("code") == -32602 and "outside" in err.get("message", ""):
            return True, f"Path traversal blocked: {err.get('message')}"
        return False, f"Expected traversal blocked, got {resp}"

    rate_limit_mw.set_ip("ip-fs")
    results.append(test_case(
        "9. fs.list ../etc -> path traversal blocked",
        '{"jsonrpc":"2.0","method":"fs.list","params":{"path":"../etc"},"id":1}',
        check_fs_traversal,
    ))

    rate_limit_mw.set_ip("ip-ratelimit")
    def check_rate_limit(resp, status):
        err = resp.get("error", {}) if resp else {}
        if err.get("code") == -32000:
            return True, "11th request rate-limited with -32000"
        return False, f"Expected code=-32000 on 11th request, got {resp}"

    print(f"\n{'='*60}")
    print("TEST: 10. Rate limit - 11 requests in 1 second")
    print(f"{'='*60}")
    last_response = None
    for i in range(11):
        raw = f'{{"jsonrpc":"2.0","method":"math.add","params":[1,2],"id":{i+1}}}'.encode()
        last_response, status = dispatcher.dispatch(raw)
        print(f"  Request {i+1}: code={last_response.get('error',{}).get('code','OK') if last_response else 'OK'}")

    ok, msg = check_rate_limit(last_response, 200)
    print(f"Result: {'✓ PASS' if ok else '✗ FAIL'} - {msg}")
    results.append(ok)

    print(f"\n{'='*60}")
    passed = sum(results)
    total = len(results)
    print(f"FINAL RESULT: {passed}/{total} tests passed")
    print(f"{'='*60}")

    return passed == total


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
