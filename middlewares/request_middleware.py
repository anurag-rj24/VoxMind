from flask import current_app, request
from configs.settings import get_settings
from services.ai_service import resolve_ai_config
from services.notes_service import list_notes


def inject_global_data():
    settings = get_settings()
    db_path = current_app.config.get("DB_PATH")
    try:
        pending_count = len(list_notes(status="PENDING", db_path=db_path))
    except Exception:
        pending_count = 0

    ai_cfg = resolve_ai_config(db_path=db_path)
    return {
        "app_name": settings.app_name,
        "app_tagline": settings.app_tagline,
        "current_path": request.path,
        "pending_notes_count": pending_count,
        "gemini_configured": bool(ai_cfg["gemini_key"]),
        "ai_configured": bool(ai_cfg["gemini_key"] or ai_cfg["openai_key"]),
        "news_configured": settings.has_news_key,
    }
