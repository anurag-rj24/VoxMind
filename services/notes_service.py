from typing import Any
from database.connection import db_session
from services.audit_service import log_event
from utils.validators import normalize_priority, sanitize_text


def list_notes(status: str | None = None, db_path: str | None = None) -> list[dict[str, Any]]:
    params: list[Any] = []
    where = ""
    if status and status.upper() != "ALL":
        where = "WHERE status = ?"
        params.append(status.upper())

    sql = f"""
        SELECT id, title, details, priority, status, due_date, created_at
        FROM notes_tasks {where}
        ORDER BY
            CASE status WHEN 'PENDING' THEN 0 ELSE 1 END,
            CASE priority WHEN 'HIGH' THEN 0 WHEN 'MEDIUM' THEN 1 ELSE 2 END,
            id DESC
    """
    with db_session(db_path) as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    return [dict(r) for r in rows]


def create_note(
    title: str,
    details: str = "",
    priority: str = "MEDIUM",
    due_date: str = "",
    db_path: str | None = None,
) -> tuple[bool, str, int | None]:
    clean_title = sanitize_text(title, 160)
    if not clean_title:
        return False, "Task title is required.", None

    with db_session(db_path) as conn:
        cursor = conn.execute(
            "INSERT INTO notes_tasks (title, details, priority, status, due_date) VALUES (?, ?, ?, 'PENDING', ?)",
            (clean_title, sanitize_text(details, 500), normalize_priority(priority), sanitize_text(due_date, 30)),
        )
        note_id = int(cursor.lastrowid)

    log_event("user", "NOTE_CREATE", "notes_tasks", f"Created task #{note_id}: {clean_title}", db_path)
    return True, f"Task '{clean_title}' saved.", note_id


def toggle_note_status(note_id: int, db_path: str | None = None) -> str | None:
    with db_session(db_path) as conn:
        row = conn.execute("SELECT status FROM notes_tasks WHERE id = ?", (note_id,)).fetchone()
        if not row:
            return None
        next_status = "COMPLETED" if row["status"] == "PENDING" else "PENDING"
        conn.execute("UPDATE notes_tasks SET status = ? WHERE id = ?", (next_status, note_id))

    log_event("user", "NOTE_TOGGLE", "notes_tasks", f"Task #{note_id} -> {next_status}", db_path)
    return next_status


def delete_note(note_id: int, db_path: str | None = None) -> bool:
    with db_session(db_path) as conn:
        deleted = conn.execute("DELETE FROM notes_tasks WHERE id = ?", (note_id,)).rowcount > 0
    if deleted:
        log_event("user", "NOTE_DELETE", "notes_tasks", f"Deleted task #{note_id}.", db_path)
    return deleted
