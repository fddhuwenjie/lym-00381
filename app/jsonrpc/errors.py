class JsonRpcError(Exception):
    code = -32000
    message = "Server error"

    def __init__(self, message=None, data=None, id=None):
        self.message = message or self.__class__.message
        self.data = data
        self.id = id
        super().__init__(self.message)

    def to_dict(self):
        result = {
            "code": self.code,
            "message": self.message,
        }
        if self.data is not None:
            result["data"] = self.data
        return result


class ParseError(JsonRpcError):
    code = -32700
    message = "Parse error"


class InvalidRequestError(JsonRpcError):
    code = -32600
    message = "Invalid Request"


class MethodNotFoundError(JsonRpcError):
    code = -32601
    message = "Method not found"


class InvalidParamsError(JsonRpcError):
    code = -32602
    message = "Invalid params"


class InternalError(JsonRpcError):
    code = -32603
    message = "Internal error"


class RateLimitError(JsonRpcError):
    code = -32000
    message = "Rate limit exceeded"
