import base64
from flask import current_app, jsonify, request
from configs.settings import get_settings
from services.ai_service import clear_conversation, resolve_ai_config, transcribe_audio_with_gemini
from services.audit_service import (
    get_dashboard_stats,
    get_settings_map,
    list_command_history,
    update_settings_map,
)
from services.command_router import execute_command
from services.media_service import add_bookmark, delete_bookmark, list_bookmarks
from services.news_service import fetch_top_headlines
from services.notes_service import create_note, delete_note, list_notes, toggle_note_status
from services.speech_service import SpeechService


def _delete_response(deleted: bool, entity_name: str):
    if deleted:
        return jsonify({"status": "ok", "message": f"{entity_name} deleted."})
    return jsonify({"status": "error", "message": f"{entity_name} not found."}), 404


def _public_settings(db_path: str | None) -> dict[str, str]:
    raw = get_settings_map(db_path=db_path)
    return {k: v for k, v in raw.items() if not k.endswith("_api_key")}


def register_api_routes(app):
    def db_path():
        return current_app.config.get("DB_PATH")

    @app.route("/api/health", methods=["GET"])
    def api_health():
        settings = get_settings()
        db = db_path()
        ai_cfg = resolve_ai_config(db_path=db)
        return jsonify(
            {
                "status": "ok",
                "service": settings.app_name,
                "stats": get_dashboard_stats(db_path=db),
                "capabilities": {
                    "gemini_configured": bool(ai_cfg["gemini_key"]),
                    "openai_configured": bool(ai_cfg["openai_key"]),
                    "news_configured": settings.has_news_key,
                    "speech": SpeechService().capabilities(),
                },
            }
        )

    @app.route("/api/command", methods=["POST"])
    def api_execute_command():
        payload = request.get_json(silent=True) or {}
        command_text = str(payload.get("command", "")).strip()
        session_id = str(payload.get("session_id", "api")).strip() or "api"
        if not command_text:
            return jsonify({"status": "error", "message": "Field 'command' is required."}), 400

        result = execute_command(command_text, source="api", session_id=session_id, db_path=db_path())
        return jsonify({"status": "ok", "data": result})

    @app.route("/api/voice-command", methods=["POST"])
    def api_voice_command():
        db = db_path()
        audio_bytes = b""
        mime_type = "audio/webm"
        session_id = "voice"

        if "audio" in request.files:
            file_storage = request.files["audio"]
            audio_bytes = file_storage.read()
            mime_type = file_storage.mimetype or request.form.get("mime_type", "audio/webm")
            session_id = request.form.get("session_id", "voice").strip() or "voice"
        else:
            payload = request.get_json(silent=True) or {}
            b64_data = str(payload.get("audio_b64", "")).strip()
            mime_type = str(payload.get("mime_type", "audio/webm")).strip() or "audio/webm"
            session_id = str(payload.get("session_id", "voice")).strip() or "voice"
            if b64_data:
                try:
                    audio_bytes = base64.b64decode(b64_data)
                except Exception:
                    return jsonify({"status": "error", "message": "Invalid base64 audio payload."}), 400

        if not audio_bytes:
            return jsonify({"status": "error", "message": "Audio payload is required."}), 400

        ok, transcript_or_err = transcribe_audio_with_gemini(audio_bytes, mime_type=mime_type, db_path=db)
        if not ok:
            return jsonify({"status": "error", "message": transcript_or_err}), 400

        result = execute_command(transcript_or_err, source="voice", session_id=session_id, db_path=db)
        result["transcript"] = transcript_or_err
        return jsonify({"status": "ok", "data": result})

    @app.route("/api/history", methods=["GET"])
    def api_history():
        limit = min(int(request.args.get("limit", 50)), 200)
        records = list_command_history(
            limit=limit,
            intent=request.args.get("intent"),
            query=request.args.get("q"),
            db_path=db_path(),
        )
        return jsonify({"status": "ok", "count": len(records), "data": records})

    @app.route("/api/media", methods=["GET", "POST"])
    def api_media():
        db = db_path()
        if request.method == "GET":
            items = list_bookmarks(category=request.args.get("category"), db_path=db)
            return jsonify({"status": "ok", "count": len(items), "data": items})

        payload = request.get_json(silent=True) or {}
        ok, msg = add_bookmark(
            alias=str(payload.get("alias", "")),
            title=str(payload.get("title", "")),
            url=str(payload.get("url", "")),
            category=str(payload.get("category", "music")),
            db_path=db,
        )
        return jsonify({"status": "ok" if ok else "error", "message": msg}), (201 if ok else 400)

    @app.route("/api/media/<int:bookmark_id>", methods=["DELETE"])
    def api_delete_media(bookmark_id: int):
        return _delete_response(delete_bookmark(bookmark_id, db_path=db_path()), "Bookmark")

    @app.route("/api/notes", methods=["GET", "POST"])
    def api_notes():
        db = db_path()
        if request.method == "GET":
            items = list_notes(status=request.args.get("status"), db_path=db)
            return jsonify({"status": "ok", "count": len(items), "data": items})

        payload = request.get_json(silent=True) or {}
        ok, msg, note_id = create_note(
            title=str(payload.get("title", "")),
            details=str(payload.get("details", "")),
            priority=str(payload.get("priority", "MEDIUM")),
            due_date=str(payload.get("due_date", "")),
            db_path=db,
        )
        return jsonify({"status": "ok" if ok else "error", "message": msg, "id": note_id}), (201 if ok else 400)

    @app.route("/api/notes/<int:note_id>/toggle", methods=["PATCH", "POST"])
    def api_toggle_note(note_id: int):
        new_status = toggle_note_status(note_id, db_path=db_path())
        if not new_status:
            return jsonify({"status": "error", "message": "Task not found."}), 404
        return jsonify({"status": "ok", "new_status": new_status})

    @app.route("/api/notes/<int:note_id>", methods=["DELETE"])
    def api_delete_note(note_id: int):
        return _delete_response(delete_note(note_id, db_path=db_path()), "Task")

    @app.route("/api/news", methods=["GET"])
    def api_news():
        res = fetch_top_headlines(
            country=request.args.get("country"),
            category=request.args.get("category"),
            query=request.args.get("q"),
            limit=int(request.args.get("limit", 5)),
        )
        return jsonify({"status": "ok" if res["ok"] else "fallback", "data": res})

    @app.route("/api/settings", methods=["GET", "POST"])
    def api_settings():
        db = db_path()
        if request.method == "GET":
            return jsonify({"status": "ok", "data": _public_settings(db)})

        payload = request.get_json(silent=True) or {}
        if not isinstance(payload, dict) or not payload:
            return jsonify({"status": "error", "message": "JSON object of settings required."}), 400
        allowed = {
            "assistant_name",
            "ai_provider",
            "gemini_api_key",
            "gemini_model",
            "openai_api_key",
            "openai_model",
            "wake_words",
            "tts_engine",
            "news_country",
            "voice_enabled",
        }
        filtered = {k: str(v).strip() for k, v in payload.items() if k in allowed and str(v).strip()}
        if not filtered:
            return jsonify({"status": "error", "message": "No valid setting keys provided."}), 400
        update_settings_map(filtered, db_path=db)
        masked = ["***" if k.endswith("_api_key") else k for k in sorted(filtered.keys())]
        return jsonify({"status": "ok", "updated": masked})

    @app.route("/api/conversation/clear", methods=["POST"])
    def api_clear_conversation():
        payload = request.get_json(silent=True) or {}
        session_id = str(payload.get("session_id", "api")).strip() or "api"
        removed = clear_conversation(session_id=session_id, db_path=db_path())
        return jsonify({"status": "ok", "removed": removed})
