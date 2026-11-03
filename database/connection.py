import os
import sqlite3
from contextlib import contextmanager
from configs.settings import get_settings


def get_db_path() -> str:
    return get_settings().db_path


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    target = db_path or get_db_path()
    parent_dir = os.path.dirname(os.path.abspath(target))
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)
    conn = sqlite3.connect(target, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session(db_path: str | None = None):
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
