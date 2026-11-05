import base64
import json
import urllib.error
import urllib.request
from typing import Any
from configs.settings import get_settings
from database.connection import db_session
from services.audit_service import get_settings_map

SYSTEM_PROMPT = (
    "You are VoxMind, a concise, accurate, and professional AI voice and desktop automation assistant. "
    "Answer clearly in 2 to 4 sentences unless the user requests step-by-step detail."
)

GEMINI_INTERACTIONS_URL = "https://generativelanguage.googleapis.com/v1beta/interactions"


def _save_message(session_id: str, role: str, content: str, db_path: str | None = None) -> None:
    with db_session(db_path) as conn:
        conn.execute(
            "INSERT INTO conversation_messages (session_id, role, content) VALUES (?, ?, ?)",
            (session_id, role, content),
        )


def _record_turn(session_id: str, prompt: str, reply: str, db_path: str | None = None) -> None:
    _save_message(session_id, "user", prompt, db_path)
    _save_message(session_id, "assistant", reply, db_path)


def get_recent_messages(
    session_id: str = "default",
    limit: int = 8,
    db_path: str | None = None,
) -> list[dict[str, str]]:
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT role, content FROM conversation_messages WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def clear_conversation(session_id: str = "default", db_path: str | None = None) -> int:
    with db_session(db_path) as conn:
        return conn.execute("DELETE FROM conversation_messages WHERE session_id = ?", (session_id,)).rowcount


def resolve_ai_config(db_path: str | None = None) -> dict[str, str]:
    settings = get_settings()
    stored: dict[str, str] = {}
    try:
        stored = get_settings_map(db_path=db_path)
    except Exception:
        pass

    gemini_key = stored.get("gemini_api_key") or settings.gemini_api_key
    openai_key = stored.get("openai_api_key") or settings.openai_api_key
    return {
        "provider": (stored.get("ai_provider") or settings.ai_provider or "auto").lower(),
        "gemini_key": gemini_key if gemini_key != "your_gemini_api_key_here" else "",
        "gemini_model": stored.get("gemini_model") or settings.gemini_model,
        "transcribe_model": settings.gemini_transcribe_model,
        "openai_key": openai_key if openai_key != "your_openai_api_key_here" else "",
        "openai_model": stored.get("openai_model") or settings.openai_model,
    }


def _extract_rest_text(payload: dict[str, Any]) -> str:
    parts: list[str] = []
    for step in payload.get("steps", []):
        if step.get("type") == "model_output":
            for block in step.get("content", []):
                if block.get("type") == "text" and block.get("text"):
                    parts.append(block["text"])
    if parts:
        return "".join(parts).strip()
    for block in payload.get("outputs", []):
        if block.get("type") == "text" and block.get("text"):
            parts.append(block["text"])
    return "".join(parts).strip()


def _post_gemini_interaction(api_key: str, body: dict[str, Any]) -> str:
    try:
        from google import genai

        client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
        interaction = client.interactions.create(**body)
        return (getattr(interaction, "output_text", None) or "").strip()
    except ImportError:
        req = urllib.request.Request(
            GEMINI_INTERACTIONS_URL,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "x-goog-api-key": api_key,
                "Content-Type": "application/json",
                "Api-Revision": "2026-05-20",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Gemini API HTTP {exc.code}: {detail[:200]}") from exc
        return _extract_rest_text(data)


def _format_gemini_input(history: list[dict[str, str]], prompt: str) -> str:
    if not history:
        return prompt
    lines = [f"{msg['role'].capitalize()}: {msg['content']}" for msg in history[-6:]]
    lines.append(f"User: {prompt}")
    return "\n".join(lines)


def transcribe_audio_with_gemini(
    audio_bytes: bytes,
    mime_type: str = "audio/webm",
    db_path: str | None = None,
    api_key: str | None = None,
) -> tuple[bool, str]:
    cfg = resolve_ai_config(db_path=db_path)
    key = api_key if api_key is not None else cfg["gemini_key"]
    if not key:
        return False, "Gemini API key is not configured. Add GEMINI_API_KEY in Settings or .env."

    encoded = base64.b64encode(audio_bytes).decode("ascii")
    body = {
        "model": cfg["transcribe_model"],
        "input": [
            {"type": "audio", "data": encoded, "mime_type": mime_type},
        ],
    }
    try:
        transcript = _post_gemini_interaction(key, body)
        if not transcript:
            return False, "No speech detected in audio recording."
        return True, transcript.strip()
    except Exception as exc:
        return False, f"Gemini transcription failed: {exc}"


def _call_openai(prompt: str, history: list[dict[str, str]], key: str, model: str) -> tuple[str, str]:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history)
    messages.append({"role": "user", "content": prompt})
    try:
        from openai import OpenAI

        completion = OpenAI(api_key=key).chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=300,
        )
        reply = (completion.choices[0].message.content or "").strip()
        return reply or "I received an empty response from the AI model.", "SUCCESS"
    except ImportError:
        return "The 'openai' Python package is not installed.", "FALLBACK"
    except Exception as exc:
        return f"Unable to reach OpenAI service: {exc}", "ERROR"


def generate_ai_response(
    prompt: str,
    session_id: str = "default",
    db_path: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
) -> tuple[str, str]:
    cfg = resolve_ai_config(db_path=db_path)
    history = get_recent_messages(session_id=session_id, limit=8, db_path=db_path)

    use_gemini = bool(api_key or cfg["gemini_key"]) and cfg["provider"] in {"auto", "gemini"}
    if use_gemini:
        key = api_key if api_key is not None else cfg["gemini_key"]
        chosen_model = model or cfg["gemini_model"]
        thinking = "minimal" if "flash-lite" in chosen_model else "low"
        body = {
            "model": chosen_model,
            "system_instruction": SYSTEM_PROMPT,
            "input": _format_gemini_input(history, prompt),
            "generation_config": {"max_output_tokens": 350, "thinking_level": thinking},
        }
        try:
            reply = _post_gemini_interaction(key, body) or "I received an empty response from Gemini."
            _record_turn(session_id, prompt, reply, db_path)
            return reply, "SUCCESS"
        except Exception as exc:
            return f"Unable to reach Gemini service: {exc}", "ERROR"

    if cfg["openai_key"] and cfg["provider"] in {"auto", "openai"}:
        reply, status = _call_openai(prompt, history, cfg["openai_key"], model or cfg["openai_model"])
        if status == "SUCCESS":
            _record_turn(session_id, prompt, reply, db_path)
        return reply, status

    reply = (
        "No AI API key is configured, so VoxMind is running in offline mode. "
        "Add your GEMINI_API_KEY in Settings or .env to enable Gemini voice & AI intelligence. "
        "Built-in commands (open, play, tasks, math, time, diagnostics) still work offline."
    )
    _record_turn(session_id, prompt, reply, db_path)
    return reply, "FALLBACK"
