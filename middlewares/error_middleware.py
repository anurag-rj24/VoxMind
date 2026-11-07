from flask import jsonify, render_template, request


def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found_error(error):
        if request.path.startswith("/api/"):
            return jsonify({"status": "error", "code": 404, "message": "Resource not found"}), 404
        return (
            render_template(
                "error.html",
                code=404,
                title="Page Not Found",
                message="The requested resource could not be located on VoxMind.",
            ),
            404,
        )

    @app.errorhandler(500)
    def internal_error(error):
        if request.path.startswith("/api/"):
            return jsonify({"status": "error", "code": 500, "message": "Internal server error"}), 500
        return (
            render_template(
                "error.html",
                code=500,
                title="Internal Server Error",
                message="An unexpected error occurred while processing your request.",
            ),
            500,
        )
