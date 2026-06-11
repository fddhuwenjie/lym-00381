from copy import deepcopy
from typing import Optional

from ..jsonrpc.errors import InvalidParamsError

_users = {}
_next_id = 1

USER_CREATE_SCHEMA = {
    "oneOf": [
        {
            "type": "object",
            "properties": {
                "name": {"type": "string", "minLength": 1},
                "email": {"type": "string", "pattern": r"^[^\s@]+@[^\s@]+\.[^\s@]+$"},
                "age": {"type": "integer", "minimum": 0, "maximum": 150},
            },
            "required": ["name", "email"],
            "additionalProperties": False,
        },
        {
            "type": "array",
            "minItems": 2,
            "maxItems": 3,
            "prefixItems": [
                {"type": "string", "minLength": 1},
                {"type": "string", "pattern": r"^[^\s@]+@[^\s@]+\.[^\s@]+$"},
                {"type": "integer", "minimum": 0, "maximum": 150},
            ],
        },
    ]
}

USER_ID_SCHEMA = {
    "oneOf": [
        {
            "type": "object",
            "properties": {"id": {"type": "integer"}},
            "required": ["id"],
            "additionalProperties": False,
        },
        {
            "type": "array",
            "minItems": 1,
            "maxItems": 1,
            "items": {"type": "integer"},
        },
    ]
}

USER_UPDATE_SCHEMA = {
    "oneOf": [
        {
            "type": "object",
            "properties": {
                "id": {"type": "integer"},
                "name": {"type": "string", "minLength": 1},
                "email": {"type": "string", "pattern": r"^[^\s@]+@[^\s@]+\.[^\s@]+$"},
                "age": {"type": "integer", "minimum": 0, "maximum": 150},
            },
            "required": ["id"],
            "additionalProperties": False,
        },
        {
            "type": "array",
            "minItems": 2,
            "maxItems": 2,
            "prefixItems": [
                {"type": "integer"},
                {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "minLength": 1},
                        "email": {"type": "string", "pattern": r"^[^\s@]+@[^\s@]+\.[^\s@]+$"},
                        "age": {"type": "integer", "minimum": 0, "maximum": 150},
                    },
                    "additionalProperties": False,
                },
            ],
        },
    ]
}

USER_LIST_SCHEMA = {
    "oneOf": [
        {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
                "offset": {"type": "integer", "minimum": 0},
            },
            "additionalProperties": False,
        },
        {
            "type": "array",
            "minItems": 0,
            "maxItems": 2,
            "prefixItems": [
                {"type": "integer", "minimum": 1, "maximum": 100},
                {"type": "integer", "minimum": 0},
            ],
        },
    ]
}


def register(dispatcher):
    @dispatcher.method("user.create", schema=USER_CREATE_SCHEMA)
    def user_create(*args, **kwargs):
        global _next_id
        name = None
        email = None
        age = None

        if "name" in kwargs or "email" in kwargs:
            name = kwargs.get("name")
            email = kwargs.get("email")
            age = kwargs.get("age")
        elif args:
            if len(args) >= 1:
                name = args[0]
            if len(args) >= 2:
                email = args[1]
            if len(args) >= 3:
                age = args[2]

        if not name or not email:
            raise InvalidParamsError("name and email are required")

        user = {"id": _next_id, "name": name, "email": email, "age": age}
        _users[_next_id] = user
        _next_id += 1
        return deepcopy(user)

    @dispatcher.method("user.get", schema=USER_ID_SCHEMA)
    def user_get(*args, **kwargs):
        if "id" in kwargs:
            uid = kwargs["id"]
        elif args:
            uid = args[0]
        else:
            raise InvalidParamsError("id is required")

        if uid not in _users:
            raise InvalidParamsError(f"User not found: id={uid}")
        return deepcopy(_users[uid])

    @dispatcher.method("user.update", schema=USER_UPDATE_SCHEMA)
    def user_update(*args, **kwargs):
        uid = None
        name = None
        email = None
        age = _MISSING = object()

        if "id" in kwargs:
            uid = kwargs["id"]
            name = kwargs.get("name")
            email = kwargs.get("email")
            if "age" in kwargs:
                age = kwargs["age"]
        elif args:
            uid = args[0]
            if len(args) >= 2 and isinstance(args[1], dict):
                name = args[1].get("name")
                email = args[1].get("email")
                if "age" in args[1]:
                    age = args[1]["age"]

        if uid is None:
            raise InvalidParamsError("id is required")
        if uid not in _users:
            raise InvalidParamsError(f"User not found: id={uid}")

        user = _users[uid]
        if name is not None:
            user["name"] = name
        if email is not None:
            user["email"] = email
        if age is not _MISSING:
            user["age"] = age
        return deepcopy(user)

    @dispatcher.method("user.delete", schema=USER_ID_SCHEMA)
    def user_delete(*args, **kwargs):
        if "id" in kwargs:
            uid = kwargs["id"]
        elif args:
            uid = args[0]
        else:
            raise InvalidParamsError("id is required")

        if uid not in _users:
            raise InvalidParamsError(f"User not found: id={uid}")

        _users.pop(uid)
        return {"deleted": True, "id": uid}

    @dispatcher.method("user.list", schema=USER_LIST_SCHEMA)
    def user_list(*args, **kwargs):
        limit = 10
        offset = 0

        if "limit" in kwargs or "offset" in kwargs:
            limit = kwargs.get("limit", 10)
            offset = kwargs.get("offset", 0)
        elif args:
            if len(args) >= 1:
                limit = args[0]
            if len(args) >= 2:
                offset = args[1]

        all_users = list(_users.values())
        return {
            "total": len(all_users),
            "items": deepcopy(all_users[offset : offset + limit]),
        }
