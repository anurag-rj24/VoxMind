import os
import sys
from utils.init_schema import init_database


def main():
    init_database()
    port = os.environ.get("PORT", "5000")
    workers = os.environ.get("GUNICORN_WORKERS", "2")
    cmd = [
        sys.executable,
        "-m",
        "gunicorn",
        "--bind",
        f"0.0.0.0:{port}",
        "--workers",
        workers,
        "--timeout",
        "120",
        "app:app",
    ]
    os.execvp(cmd[0], cmd)


if __name__ == "__main__":
    main()
