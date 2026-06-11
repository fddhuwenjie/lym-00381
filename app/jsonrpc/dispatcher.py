import json
import logging
from typing import Any, Callable, Dict, List, Optional, Tuple

from .errors import (
    JsonRpcError,
    ParseError,
    InvalidRequestError,
    MethodNotFoundError,
    InvalidParamsError,
    InternalError,
    RateLimitError,
)
from .models import JsonRpcRequest, JsonRpcResponse

logger = logging.getLogger(__name__)


class JsonRpcDispatcher:
    def __init__(self):
        self._methods: Dict[str, Callable] = {}
        self._schemas: Dict[str, dict] = {}
        self._middlewares: List[Callable] = []

    def register_method(
        self, name: str, func: Callable, schema: Optional[dict] = None
    ) -> None:
        self._methods[name] = func
        if schema:
            self._schemas[name] = schema

    def method(self, name: Optional[str] = None, schema: Optional[dict] = None):
        def decorator(func: Callable):
            method_name = name or func.__name__
            self.register_method(method_name, func, schema)
            return func

        return decorator

    def add_middleware(self, middleware: Callable) -> None:
        self._middlewares.append(middleware)

    def _validate_request_structure(self, data: Any) -> Tuple[bool, Optional[str]]:
        if not isinstance(data, dict):
            return False, "Request must be a JSON object"
        if data.get("jsonrpc") != "2.0":
            return False, "jsonrpc field must be exactly '2.0'"
        if "method" not in data:
            return False, "method field is required"
        if not isinstance(data["method"], str):
            return False, "method must be a string"
        if "params" in data and not isinstance(data["params"], (list, dict)):
            return False, "params must be an array or object"
        return True, None

    def _parse_params(self, params: Any) -> Tuple[List[Any], Dict[str, Any]]:
        if params is None:
            return [], {}
        if isinstance(params, list):
            return params, {}
        if isinstance(params, dict):
            return [], params
        return [], {}

    def _call_method(self, request: JsonRpcRequest) -> Any:
        if request.method not in self._methods:
            raise MethodNotFoundError(
                f"Method '{request.method}' not found", id=request.id
            )

        func = self._methods[request.method]
        args, kwargs = self._parse_params(request.params)

        try:
            return func(*args, **kwargs)
        except TypeError as e:
            raise InvalidParamsError(str(e), id=request.id)
        except JsonRpcError:
            raise
        except Exception as e:
            logger.exception(f"Error executing method {request.method}")
            raise InternalError(str(e), id=request.id)

    def _run_middlewares(self, request: JsonRpcRequest) -> Optional[JsonRpcResponse]:
        for middleware in self._middlewares:
            result = middleware(request, self)
            if result is not None:
                return result
        return None

    def handle_single(self, data: dict) -> Optional[JsonRpcResponse]:
        try:
            request = JsonRpcRequest.from_dict(data)
        except Exception:
            return JsonRpcResponse.failure(
                InvalidRequestError("Invalid request structure").to_dict(), id=None
            )

        is_valid, error_msg = self._validate_request_structure(data)
        if not is_valid:
            return JsonRpcResponse.failure(
                InvalidRequestError(error_msg).to_dict(), id=data.get("id")
            )

        middleware_response = self._run_middlewares(request)
        if middleware_response is not None:
            if request.is_notification:
                return None
            return middleware_response

        try:
            result = self._call_method(request)
        except JsonRpcError as e:
            if request.is_notification:
                return None
            return JsonRpcResponse.failure(e.to_dict(), id=request.id)
        except Exception as e:
            logger.exception("Unexpected error")
            if request.is_notification:
                return None
            return JsonRpcResponse.failure(
                InternalError(str(e)).to_dict(), id=request.id
            )

        if request.is_notification:
            return None

        return JsonRpcResponse.success(result, id=request.id)

    def handle_batch(self, data: list) -> List[JsonRpcResponse]:
        if len(data) == 0:
            return [
                JsonRpcResponse.failure(
                    InvalidRequestError("Empty batch array").to_dict(), id=None
                )
            ]

        responses: List[JsonRpcResponse] = []
        for item in data:
            response = self.handle_single(item)
            if response is not None:
                responses.append(response)
        return responses

    def dispatch(self, raw_body: bytes) -> Tuple[Optional[dict], int]:
        try:
            data = json.loads(raw_body.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return (
                JsonRpcResponse.failure(
                    ParseError("Invalid JSON").to_dict(), id=None
                ).to_dict(),
                200,
            )

        if isinstance(data, list):
            responses = self.handle_batch(data)
            if not responses:
                return None, 204
            return [r.to_dict() for r in responses], 200
        elif isinstance(data, dict):
            response = self.handle_single(data)
            if response is None:
                return None, 204
            return response.to_dict(), 200
        else:
            return (
                JsonRpcResponse.failure(
                    InvalidRequestError("Request must be object or array").to_dict(),
                    id=None,
                ).to_dict(),
                200,
            )

    def get_method_names(self) -> List[str]:
        return sorted(self._methods.keys())
