from typing import Any
from database.connection import db_session
from services.audit_service import log_event
from utils.validators import is_valid_http_url, normalize_alias, normalize_category, sanitize_text


def list_bookmarks(category: str | None = None, db_path: str | None = None) -> list[dict[str, Any]]:
    params: list[Any] = []
    where = ""
    if category and category.lower() != "all":
        where = "WHERE category = ?"
        params.append(category.lower())

    sql = (
        "SELECT id, alias, title, url, category, play_count, created_at "
        f"FROM media_bookmarks {where} ORDER BY play_count DESC, alias ASC"
    )
    with db_session(db_path) as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    return [dict(r) for r in rows]


def find_bookmark(query: str, category: str | None = None, db_path: str | None = None) -> dict[str, Any] | None:
    cleaned = sanitize_text(query, 80).lower()
    if not cleaned:
        return None
    alias_candidate = normalize_alias(cleaned)

    clauses = ["(alias = ? OR LOWER(title) LIKE ?)"]
    params: list[Any] = [alias_candidate, f"%{cleaned}%"]
    if category:
        clauses.append("category = ?")
        params.append(category.lower())
    params.append(alias_candidate)

    sql = (
        "SELECT id, alias, title, url, category, play_count, created_at "
        f"FROM media_bookmarks WHERE {' AND '.join(clauses)} "
        "ORDER BY CASE WHEN alias = ? THEN 0 ELSE 1 END LIMIT 1"
    )
    with db_session(db_path) as conn:
        row = conn.execute(sql, tuple(params)).fetchone()
    return dict(row) if row else None


def add_bookmark(
    alias: str,
    title: str,
    url: str,
    category: str = "music",
    db_path: str | None = None,
) -> tuple[bool, str]:
    clean_alias = normalize_alias(alias)
    clean_title = sanitize_text(title, 100) or clean_alias
    clean_url = (url or "").strip()
    clean_category = normalize_category(category)

    if not clean_alias:
        return False, "Shortcut alias must contain letters or numbers."
    if not is_valid_http_url(clean_url):
        return False, "URL must start with http:// or https:// and include a valid host."

    try:
        with db_session(db_path) as conn:
            conn.execute(
                "INSERT INTO media_bookmarks (alias, title, url, category) VALUES (?, ?, ?, ?)",
                (clean_alias, clean_title, clean_url, clean_category),
            )
        log_event("user", "BOOKMARK_CREATE", "media_bookmarks", f"Added '{clean_alias}' ({clean_category}).", db_path)
        return True, f"Bookmark '{clean_alias}' added successfully."
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            return False, f"Alias '{clean_alias}' already exists."
        return False, f"Failed to save bookmark: {exc}"


def delete_bookmark(bookmark_id: int, db_path: str | None = None) -> bool:
    with db_session(db_path) as conn:
        deleted = conn.execute("DELETE FROM media_bookmarks WHERE id = ?", (bookmark_id,)).rowcount > 0
    if deleted:
        log_event("user", "BOOKMARK_DELETE", "media_bookmarks", f"Deleted bookmark #{bookmark_id}.", db_path)
    return deleted


def increment_play_count(bookmark_id: int, db_path: str | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute("UPDATE media_bookmarks SET play_count = play_count + 1 WHERE id = ?", (bookmark_id,))
