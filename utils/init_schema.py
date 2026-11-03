from database.connection import db_session

SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS command_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        command_text TEXT NOT NULL,
        intent TEXT NOT NULL,
        response_text TEXT NOT NULL,
        source TEXT NOT NULL DEFAULT 'web',
        status TEXT NOT NULL DEFAULT 'SUCCESS',
        latency_ms INTEGER NOT NULL DEFAULT 0,
        action_url TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS media_bookmarks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        alias TEXT NOT NULL UNIQUE,
        title TEXT NOT NULL,
        url TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT 'music',
        play_count INTEGER NOT NULL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS notes_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        details TEXT NOT NULL DEFAULT '',
        priority TEXT NOT NULL DEFAULT 'MEDIUM',
        status TEXT NOT NULL DEFAULT 'PENDING',
        due_date TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS conversation_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL DEFAULT 'default',
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        actor TEXT NOT NULL DEFAULT 'system',
        action TEXT NOT NULL,
        resource TEXT NOT NULL,
        description TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS system_settings (
        setting_key TEXT PRIMARY KEY,
        setting_value TEXT NOT NULL,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """,
]

DEFAULT_MEDIA = [
    ("stealth", "Stealth (NCS)", "https://www.youtube.com/watch?v=U47Tr9BB_wE", "music"),
    ("march", "March Track", "https://www.youtube.com/watch?v=Xqeq4b5u_Xw", "music"),
    ("skyfall", "Skyfall — Adele", "https://www.youtube.com/watch?v=DeumyOzKqgI", "music"),
    ("wolf", "Wolf Instrumental", "https://www.youtube.com/watch?v=ThCH0U6aJpU", "music"),
    ("google", "Google Search", "https://google.com", "web"),
    ("youtube", "YouTube", "https://youtube.com", "web"),
    ("linkedin", "LinkedIn", "https://linkedin.com", "web"),
    ("github", "GitHub", "https://github.com", "web"),
]

DEFAULT_SETTINGS = [
    ("assistant_name", "VoxMind"),
    ("ai_provider", "auto"),
    ("gemini_model", "gemini-3.5-flash-lite"),
    ("wake_words", "voxmind,assistant,hello"),
    ("tts_engine", "gtts"),
    ("news_country", "in"),
    ("openai_model", "gpt-4o-mini"),
    ("voice_enabled", "true"),
]

DEFAULT_NOTES = [
    ("Review daily engineering briefing", "Check top tech and world headlines via VoxMind.", "MEDIUM", "PENDING", ""),
    ("Configure Gemini API key", "Add GEMINI_API_KEY in .env or Settings for voice and AI.", "HIGH", "PENDING", ""),
]


def init_database(db_path: str | None = None, seed: bool = True) -> None:
    with db_session(db_path) as conn:
        for stmt in SCHEMA_STATEMENTS:
            conn.execute(stmt)

        if not seed:
            return

        conn.executemany(
            "INSERT OR IGNORE INTO media_bookmarks (alias, title, url, category) VALUES (?, ?, ?, ?)",
            DEFAULT_MEDIA,
        )
        conn.executemany(
            "INSERT OR IGNORE INTO system_settings (setting_key, setting_value) VALUES (?, ?)",
            DEFAULT_SETTINGS,
        )

        if conn.execute("SELECT COUNT(*) AS cnt FROM notes_tasks").fetchone()["cnt"] == 0:
            conn.executemany(
                "INSERT INTO notes_tasks (title, details, priority, status, due_date) VALUES (?, ?, ?, ?, ?)",
                DEFAULT_NOTES,
            )

        if conn.execute("SELECT COUNT(*) AS cnt FROM audit_logs").fetchone()["cnt"] == 0:
            conn.execute(
                "INSERT INTO audit_logs (actor, action, resource, description) VALUES (?, ?, ?, ?)",
                ("system", "SCHEMA_INIT", "voxmind.db", "Initialized VoxMind schema and default seed records."),
            )


if __name__ == "__main__":
    init_database()
    print("VoxMind database schema initialized successfully.")
