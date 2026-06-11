from typing import Any, Optional, Union, List


class JsonRpcRequest:
    def __init__(
        self,
        method: str,
        params: Optional[Union[List[Any], dict]] = None,
        id: Optional[Any] = None,
        jsonrpc: str = "2.0",
        raw: Optional[dict] = None,
    ):
        self.jsonrpc = jsonrpc
        self.method = method
        self.params = params
        self.id = id
        self.raw = raw or {}

    @property
    def is_notification(self) -> bool:
        return self.id is None

    @classmethod
    def from_dict(cls, data: dict) -> "JsonRpcRequest":
        return cls(
            jsonrpc=data.get("jsonrpc", "2.0"),
            method=data.get("method", ""),
            params=data.get("params"),
            id=data.get("id") if "id" in data else None,
            raw=data,
        )


class JsonRpcResponse:
    def __init__(
        self,
        result: Optional[Any] = None,
        error: Optional[dict] = None,
        id: Optional[Any] = None,
        jsonrpc: str = "2.0",
    ):
        self.jsonrpc = jsonrpc
        self.result = result
        self.error = error
        self.id = id

    def to_dict(self) -> dict:
        response = {"jsonrpc": self.jsonrpc, "id": self.id}
        if self.error is not None:
            response["error"] = self.error
        else:
            response["result"] = self.result
        return response

    @classmethod
    def success(cls, result: Any, id: Any) -> "JsonRpcResponse":
        return cls(result=result, id=id)

    @classmethod
    def failure(cls, error: dict, id: Any) -> "JsonRpcResponse":
        return cls(error=error, id=id)
