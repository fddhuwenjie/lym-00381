MATH_SCHEMA = {
    "oneOf": [
        {
            "type": "object",
            "properties": {
                "a": {"type": "number"},
                "b": {"type": "number"},
            },
            "required": ["a", "b"],
            "additionalProperties": False,
        },
        {
            "type": "array",
            "items": {"type": "number"},
            "minItems": 2,
            "maxItems": 2,
        },
    ]
}


def _get_two_numbers(args, kwargs):
    if args and len(args) >= 2:
        return args[0], args[1]
    if "a" in kwargs and "b" in kwargs:
        return kwargs["a"], kwargs["b"]
    from ..jsonrpc.errors import InvalidParamsError
    raise InvalidParamsError("Expected two numeric parameters: a and b")


def register(dispatcher):
    @dispatcher.method("math.add", schema=MATH_SCHEMA)
    def add(*args, **kwargs):
        a, b = _get_two_numbers(args, kwargs)
        return a + b

    @dispatcher.method("math.sub", schema=MATH_SCHEMA)
    def sub(*args, **kwargs):
        a, b = _get_two_numbers(args, kwargs)
        return a - b

    @dispatcher.method("math.mul", schema=MATH_SCHEMA)
    def mul(*args, **kwargs):
        a, b = _get_two_numbers(args, kwargs)
        return a * b

    @dispatcher.method("math.div", schema=MATH_SCHEMA)
    def div(*args, **kwargs):
        a, b = _get_two_numbers(args, kwargs)
        if b == 0:
            from ..jsonrpc.errors import InvalidParamsError
            raise InvalidParamsError("Division by zero")
        return a / b
