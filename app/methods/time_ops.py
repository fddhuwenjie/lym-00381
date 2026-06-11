from datetime import datetime, timezone


TIME_NOW_SCHEMA = {
    "oneOf": [
        {
            "type": "object",
            "properties": {
                "timezone": {"type": "string"},
                "format": {"type": "string"},
            },
            "additionalProperties": False,
        },
        {
            "type": "array",
            "minItems": 0,
            "maxItems": 2,
            "prefixItems": [
                {"type": "string"},
                {"type": "string"},
            ],
        },
    ]
}


def register(dispatcher):
    @dispatcher.method("time.now", schema=TIME_NOW_SCHEMA)
    def now(*args, **kwargs):
        tz = None
        fmt = None

        if "timezone" in kwargs:
            tz = kwargs["timezone"]
            fmt = kwargs.get("format")
        elif "format" in kwargs:
            fmt = kwargs["format"]
        elif args:
            if len(args) >= 1:
                tz = args[0]
            if len(args) >= 2:
                fmt = args[1]

        if tz:
            try:
                import zoneinfo
                tz_obj = zoneinfo.ZoneInfo(tz)
            except Exception:
                from ..jsonrpc.errors import InvalidParamsError
                raise InvalidParamsError(f"Invalid timezone: {tz}")
        else:
            tz_obj = timezone.utc

        dt = datetime.now(tz_obj)

        if fmt:
            return dt.strftime(fmt)
        return {
            "iso": dt.isoformat(),
            "timestamp": dt.timestamp(),
            "timezone": str(dt.tzinfo),
        }
