from typing import Any
from database.connection import db_session
from models.entities import CommandRecord


def log_event(
    actor: str,
    action: str,
    resource: str,
    description: str = "",
    db_path: str | None = None,
) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "INSERT INTO audit_logs (actor, action, resource, description) VALUES (?, ?, ?, ?)",
            (actor, action, resource, description),
        )


def list_audit_logs(limit: int = 100, db_path: str | None = None) -> list[dict[str, Any]]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT id, actor, action, resource, description, created_at FROM audit_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def log_command(record: CommandRecord, db_path: str | None = None) -> int:
    with db_session(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO command_history
                (command_text, intent, response_text, source, status, latency_ms, action_url)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record.command_text,
                record.intent,
                record.response_text,
                record.source,
                record.status,
                record.latency_ms,
                record.action_url,
            ),
        )
        return int(cursor.lastrowid)


def list_command_history(
    limit: int = 50,
    intent: str | None = None,
    query: str | None = None,
    db_path: str | None = None,
) -> list[dict[str, Any]]:
    clauses = ["1=1"]
    params: list[Any] = []
    if intent and intent.upper() != "ALL":
        clauses.append("intent = ?")
        params.append(intent.upper())
    if query:
        clauses.append("(command_text LIKE ? OR response_text LIKE ?)")
        like_term = f"%{query.strip()}%"
        params.extend([like_term, like_term])

    params.append(limit)
    sql = (
        "SELECT id, command_text, intent, response_text, source, status, latency_ms, action_url, created_at "
        f"FROM command_history WHERE {' AND '.join(clauses)} ORDER BY id DESC LIMIT ?"
    )
    with db_session(db_path) as conn:
        rows = conn.execute(sql, tuple(params)).fetchall()
    return [dict(r) for r in rows]


def get_dashboard_stats(db_path: str | None = None) -> dict[str, Any]:
    with db_session(db_path) as conn:
        total_commands = conn.execute("SELECT COUNT(*) AS cnt FROM command_history").fetchone()["cnt"]
        avg_ms = conn.execute(
            "SELECT COALESCE(ROUND(AVG(latency_ms)), 0) AS avg_ms FROM command_history"
        ).fetchone()["avg_ms"]
        total_media = conn.execute("SELECT COUNT(*) AS cnt FROM media_bookmarks").fetchone()["cnt"]
        pending_notes = conn.execute(
            "SELECT COUNT(*) AS cnt FROM notes_tasks WHERE status = 'PENDING'"
        ).fetchone()["cnt"]
        completed_notes = conn.execute(
            "SELECT COUNT(*) AS cnt FROM notes_tasks WHERE status = 'COMPLETED'"
        ).fetchone()["cnt"]
        intent_rows = conn.execute(
            "SELECT intent, COUNT(*) AS count FROM command_history GROUP BY intent ORDER BY count DESC"
        ).fetchall()

    return {
        "total_commands": total_commands,
        "avg_latency_ms": int(avg_ms or 0),
        "total_media": total_media,
        "pending_notes": pending_notes,
        "completed_notes": completed_notes,
        "intent_breakdown": [dict(r) for r in intent_rows],
    }


def get_settings_map(db_path: str | None = None) -> dict[str, str]:
    with db_session(db_path) as conn:
        rows = conn.execute("SELECT setting_key, setting_value FROM system_settings").fetchall()
    return {r["setting_key"]: r["setting_value"] for r in rows}


def update_settings_map(updates: dict[str, str], db_path: str | None = None) -> None:
    with db_session(db_path) as conn:
        for key, value in updates.items():
            conn.execute(
                """
                INSERT INTO system_settings (setting_key, setting_value, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(setting_key) DO UPDATE SET
                    setting_value = excluded.setting_value,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (key, str(value)),
            )
    log_event(
        actor="admin",
        action="SETTINGS_UPDATE",
        resource="system_settings",
        description=f"Updated settings: {', '.join(sorted(updates.keys()))}",
        db_path=db_path,
    )
