from typing import Any, Optional

try:
    from jsonschema import validate, ValidationError, SchemaError
except ImportError:
    validate = None
    ValidationError = Exception
    SchemaError = Exception

from ..jsonrpc.errors import InvalidParamsError
from ..jsonrpc.models import JsonRpcRequest, JsonRpcResponse


def _format_validation_error(exc: ValidationError) -> str:
    path = ".".join(str(p) for p in exc.absolute_path) if exc.absolute_path else "params"
    return f"Field '{path}': {exc.message}"


class SchemaValidatorMiddleware:
    def __init__(self, dispatcher):
        self._dispatcher = dispatcher

    def __call__(self, request: JsonRpcRequest, dispatcher) -> Optional[JsonRpcResponse]:
        schema = self._dispatcher._schemas.get(request.method)
        if schema is None or request.params is None:
            return None

        if validate is None:
            return None

        try:
            if isinstance(request.params, list):
                validate(instance=request.params, schema=schema)
            elif isinstance(request.params, dict):
                validate(instance=request.params, schema=schema)
        except SchemaError as e:
            error = InvalidParamsError(f"Schema configuration error: {e.message}", id=request.id)
            return JsonRpcResponse.failure(error.to_dict(), id=request.id)
        except ValidationError as e:
            error_msg = _format_validation_error(e)
            error = InvalidParamsError(error_msg, id=request.id, data={
                "field": ".".join(str(p) for p in e.absolute_path) if e.absolute_path else "params",
                "validator": e.validator,
                "message": e.message,
            })
            return JsonRpcResponse.failure(error.to_dict(), id=request.id)

        return None
