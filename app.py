from flask import Flask
from configs.settings import get_settings
from middlewares.error_middleware import register_error_handlers
from middlewares.request_middleware import inject_global_data
from routes import register_routes
from utils.init_schema import init_database


def create_app(db_path: str | None = None) -> Flask:
    settings = get_settings()
    application = Flask(__name__)
    application.secret_key = settings.secret_key
    if db_path:
        application.config["DB_PATH"] = db_path

    init_database(db_path=application.config.get("DB_PATH"))
    application.context_processor(inject_global_data)
    register_error_handlers(application)
    register_routes(application)
    return application


app = create_app()


if __name__ == "__main__":
    settings = get_settings()
    print(f"{settings.app_name} Command Center running at http://127.0.0.1:{settings.port}")
    app.run(host="0.0.0.0", port=settings.port, debug=settings.debug)
