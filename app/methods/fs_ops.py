import os
from pathlib import Path

from ..jsonrpc.errors import InvalidParamsError

FS_ALLOWED_ROOT = os.environ.get(
    "JSONRPC_FS_ROOT",
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "public")),
)


def _safe_resolve(path: str) -> Path:
    root = Path(FS_ALLOWED_ROOT).resolve()
    target = (root / path).resolve()

    try:
        target.relative_to(root)
    except ValueError:
        raise InvalidParamsError(f"Access denied: path '{path}' is outside allowed root")

    return target


FS_LIST_SCHEMA = {
    "oneOf": [
        {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "recursive": {"type": "boolean"},
            },
            "required": ["path"],
            "additionalProperties": False,
        },
        {
            "type": "array",
            "minItems": 1,
            "maxItems": 2,
            "prefixItems": [
                {"type": "string"},
                {"type": "boolean"},
            ],
        },
    ]
}


def register(dispatcher):
    @dispatcher.method("fs.list", schema=FS_LIST_SCHEMA)
    def list_dir(*args, **kwargs):
        if "path" in kwargs:
            path = kwargs["path"]
            recursive = kwargs.get("recursive", False)
        elif args:
            path = args[0]
            recursive = args[1] if len(args) > 1 else False
        else:
            path = "."
            recursive = False

        target = _safe_resolve(path)

        if not target.exists():
            raise InvalidParamsError(f"Path not found: {path}")
        if not target.is_dir():
            raise InvalidParamsError(f"Path is not a directory: {path}")

        result = []
        if recursive:
            for item in target.rglob("*"):
                rel = item.relative_to(target)
                result.append(
                    {
                        "name": str(rel),
                        "type": "directory" if item.is_dir() else "file",
                        "size": item.stat().st_size if item.is_file() else 0,
                    }
                )
        else:
            for item in target.iterdir():
                result.append(
                    {
                        "name": item.name,
                        "type": "directory" if item.is_dir() else "file",
                        "size": item.stat().st_size if item.is_file() else 0,
                    }
                )
        return sorted(result, key=lambda x: (x["type"] != "directory", x["name"]))
