from routes.api_routes import register_api_routes
from routes.dashboard_routes import register_dashboard_routes


def register_routes(app):
    register_dashboard_routes(app)
    register_api_routes(app)


__all__ = ["register_routes", "register_dashboard_routes", "register_api_routes"]
