from .math_ops import register as register_math
from .string_ops import register as register_string
from .fs_ops import register as register_fs
from .time_ops import register as register_time
from .user_ops import register as register_user


def register_all(dispatcher):
    register_math(dispatcher)
    register_string(dispatcher)
    register_fs(dispatcher)
    register_time(dispatcher)
    register_user(dispatcher)


__all__ = ["register_all"]
