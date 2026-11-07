from flask import Response, current_app, flash, redirect, render_template, request, url_for
from configs.settings import get_settings
from services.ai_service import clear_conversation, get_recent_messages, resolve_ai_config
from services.audit_service import (
    get_dashboard_stats,
    get_settings_map,
    list_audit_logs,
    list_command_history,
    update_settings_map,
)
from services.command_router import execute_command
from services.media_service import add_bookmark, delete_bookmark, list_bookmarks
from services.notes_service import create_note, delete_note, list_notes, toggle_note_status
from services.speech_service import SpeechService
from utils.export_helper import rows_to_csv


def register_dashboard_routes(app):
    def db_path():
        return current_app.config.get("DB_PATH")

    @app.route("/", methods=["GET"])
    def dashboard():
        db = db_path()
        return render_template(
            "dashboard.html",
            stats=get_dashboard_stats(db_path=db),
            recent_commands=list_command_history(limit=8, db_path=db),
            quick_bookmarks=list_bookmarks(db_path=db)[:6],
            pending_notes=list_notes(status="PENDING", db_path=db)[:5],
            chat_turns=get_recent_messages(session_id="web", limit=8, db_path=db),
        )

    @app.route("/command", methods=["POST"])
    def submit_command():
        command_text = request.form.get("command", "").strip()
        if not command_text:
            flash("Please enter a command to execute.", "error")
            return redirect(url_for("dashboard"))
        result = execute_command(command_text, source="web", session_id="web", db_path=db_path())
        flash(f"[{result['intent']}] {result['response_text']}", "success")
        return redirect(url_for("dashboard"))

    @app.route("/conversation/clear", methods=["POST"])
    def reset_conversation():
        clear_conversation(session_id="web", db_path=db_path())
        flash("AI conversation context cleared.", "success")
        return redirect(url_for("dashboard"))

    @app.route("/media", methods=["GET", "POST"])
    def media_library():
        db = db_path()
        if request.method == "POST":
            ok, msg = add_bookmark(
                alias=request.form.get("alias", ""),
                title=request.form.get("title", ""),
                url=request.form.get("url", ""),
                category=request.form.get("category", "music"),
                db_path=db,
            )
            flash(msg, "success" if ok else "error")
            return redirect(url_for("media_library"))

        selected_category = request.args.get("category", "all").lower()
        return render_template(
            "media.html",
            bookmarks=list_bookmarks(category=selected_category, db_path=db),
            selected_category=selected_category,
        )

    @app.route("/media/delete/<int:bookmark_id>", methods=["POST"])
    def remove_media(bookmark_id: int):
        ok = delete_bookmark(bookmark_id, db_path=db_path())
        flash("Bookmark removed." if ok else "Bookmark not found.", "success" if ok else "error")
        return redirect(url_for("media_library"))

    @app.route("/notes", methods=["GET", "POST"])
    def notes_workspace():
        db = db_path()
        if request.method == "POST":
            ok, msg, _ = create_note(
                title=request.form.get("title", ""),
                details=request.form.get("details", ""),
                priority=request.form.get("priority", "MEDIUM"),
                due_date=request.form.get("due_date", ""),
                db_path=db,
            )
            flash(msg, "success" if ok else "error")
            return redirect(url_for("notes_workspace"))

        status_filter = request.args.get("status", "ALL").upper()
        return render_template("notes.html", notes=list_notes(status=status_filter, db_path=db), status_filter=status_filter)

    @app.route("/notes/toggle/<int:note_id>", methods=["POST"])
    def toggle_note(note_id: int):
        new_status = toggle_note_status(note_id, db_path=db_path())
        flash(f"Task marked as {new_status}." if new_status else "Task not found.", "success" if new_status else "error")
        return redirect(url_for("notes_workspace"))

    @app.route("/notes/delete/<int:note_id>", methods=["POST"])
    def remove_note(note_id: int):
        ok = delete_note(note_id, db_path=db_path())
        flash("Task deleted." if ok else "Task not found.", "success" if ok else "error")
        return redirect(url_for("notes_workspace"))

    @app.route("/history", methods=["GET"])
    def command_history():
        intent_filter = request.args.get("intent", "ALL").upper()
        query = request.args.get("q", "").strip()
        records = list_command_history(limit=100, intent=intent_filter, query=query, db_path=db_path())
        return render_template("history.html", records=records, intent_filter=intent_filter, query=query)

    @app.route("/history/export", methods=["GET"])
    def export_history_csv():
        intent_filter = request.args.get("intent", "ALL").upper()
        query = request.args.get("q", "").strip()
        records = list_command_history(limit=500, intent=intent_filter, query=query, db_path=db_path())
        csv_body = rows_to_csv(
            records,
            ["id", "command_text", "intent", "response_text", "source", "status", "latency_ms", "action_url", "created_at"],
        )
        return Response(
            csv_body,
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=voxmind_command_history.csv"},
        )

    @app.route("/settings", methods=["GET", "POST"])
    def settings_view():
        db = db_path()
        if request.method == "POST":
            updates = {
                "assistant_name": request.form.get("assistant_name", "VoxMind").strip() or "VoxMind",
                "ai_provider": request.form.get("ai_provider", "auto").strip().lower(),
                "gemini_model": request.form.get("gemini_model", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite",
                "wake_words": request.form.get("wake_words", "voxmind,assistant,hello").strip(),
                "tts_engine": request.form.get("tts_engine", "gtts").strip().lower(),
                "news_country": request.form.get("news_country", "in").strip().lower(),
                "openai_model": request.form.get("openai_model", "gpt-4o-mini").strip(),
            }
            gemini_key_input = request.form.get("gemini_api_key", "").strip()
            if gemini_key_input:
                updates["gemini_api_key"] = gemini_key_input
            openai_key_input = request.form.get("openai_api_key", "").strip()
            if openai_key_input:
                updates["openai_api_key"] = openai_key_input

            update_settings_map(updates, db_path=db)
            flash("Configuration updated and logged.", "success")
            return redirect(url_for("settings_view"))

        persisted = {k: v for k, v in get_settings_map(db_path=db).items() if not k.endswith("_api_key")}
        return render_template(
            "settings.html",
            persisted=persisted,
            ai_cfg=resolve_ai_config(db_path=db),
            runtime_settings=get_settings(),
            speech_caps=SpeechService().capabilities(),
            audit_logs=list_audit_logs(limit=25, db_path=db),
        )
