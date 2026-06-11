CONCAT_SCHEMA = {
    "oneOf": [
        {
            "type": "object",
            "properties": {
                "strings": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "separator": {"type": "string"},
            },
            "required": ["strings"],
            "additionalProperties": False,
        },
        {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 1,
        },
    ]
}

TEXT_SCHEMA = {
    "oneOf": [
        {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
            "additionalProperties": False,
        },
        {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 1,
            "maxItems": 1,
        },
    ]
}


def register(dispatcher):
    @dispatcher.method("string.concat", schema=CONCAT_SCHEMA)
    def concat(*args, **kwargs):
        if "strings" in kwargs:
            strings = kwargs["strings"]
            separator = kwargs.get("separator", "")
        elif args:
            if len(args) == 1 and isinstance(args[0], list):
                strings = args[0]
                separator = ""
            elif len(args) >= 2 and isinstance(args[0], list):
                strings = args[0]
                separator = args[1] if isinstance(args[1], str) else ""
            else:
                strings = list(args)
                separator = ""
        else:
            from ..jsonrpc.errors import InvalidParamsError
            raise InvalidParamsError("Missing required parameter: strings")
        return separator.join(strings)

    @dispatcher.method("string.upper", schema=TEXT_SCHEMA)
    def upper(*args, **kwargs):
        if "text" in kwargs:
            text = kwargs["text"]
        elif args:
            text = args[0]
        else:
            from ..jsonrpc.errors import InvalidParamsError
            raise InvalidParamsError("Missing required parameter: text")
        return text.upper() if text else ""

    @dispatcher.method("string.lower", schema=TEXT_SCHEMA)
    def lower(*args, **kwargs):
        if "text" in kwargs:
            text = kwargs["text"]
        elif args:
            text = args[0]
        else:
            from ..jsonrpc.errors import InvalidParamsError
            raise InvalidParamsError("Missing required parameter: text")
        return text.lower() if text else ""
