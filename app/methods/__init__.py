from .math_ops import register as register_math
from .string_ops import register as register_string
from .fs_ops import register as register_fs
from .time_ops import register as register_time
from .user_ops import register as register_user
from .pubsub_ops import register as register_pubsub
from .pubsub_ops import set_ws_manager


def register_all(dispatcher, ws_manager=None):
    register_math(dispatcher)
    register_string(dispatcher)
    register_fs(dispatcher)
    register_time(dispatcher)
    register_user(dispatcher)
    register_pubsub(dispatcher)
    if ws_manager is not None:
        set_ws_manager(ws_manager)


__all__ = ["register_all", "set_ws_manager"]
