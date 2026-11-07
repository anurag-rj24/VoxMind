from middlewares.error_middleware import register_error_handlers
from middlewares.request_middleware import inject_global_data

__all__ = ["inject_global_data", "register_error_handlers"]
