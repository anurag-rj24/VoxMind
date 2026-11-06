import ast
import operator
import os
import platform
import re
import time
import urllib.parse
import webbrowser
from datetime import datetime
from typing import Any

from configs.settings import get_settings
from models.entities import CommandRecord
from services.ai_service import generate_ai_response
from services.audit_service import log_command
from services.media_service import find_bookmark, increment_play_count, list_bookmarks
from services.news_service import fetch_top_headlines
from services.notes_service import create_note, list_notes
from utils.validators import is_valid_http_url, sanitize_text

_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_NEWS_CATEGORIES = ("technology", "business", "science", "sports", "health", "entertainment")

_KNOWN_SITES = {
    "google": "https://google.com",
    "youtube": "https://youtube.com",
    "github": "https://github.com",
    "linkedin": "https://linkedin.com",
    "facebook": "https://facebook.com",
    "instagram": "https://instagram.com",
    "gmail": "https://mail.google.com",
    "chatgpt": "https://chatgpt.com",
    "gemini": "https://gemini.google.com",
    "wikipedia": "https://wikipedia.org",
    "reddit": "https://reddit.com",
    "twitter": "https://x.com",
    "x": "https://x.com",
    "spotify": "https://open.spotify.com",
    "netflix": "https://netflix.com",
    "amazon": "https://amazon.in",
    "flipkart": "https://flipkart.com",
    "naukri": "https://naukri.com",
    "whatsapp": "https://web.whatsapp.com",
    "stackoverflow": "https://stackoverflow.com",
}

_DOMAIN_PATTERN = re.compile(r"^[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+(?::\d+)?(?:/[^\s]*)?$")


def _strip_trailing_punct(text: str) -> str:
    return text.strip().rstrip(".,!?;:")


def _safe_eval_math(expr: str) -> float | int | None:
    cleaned = expr.strip()
    if not cleaned or len(cleaned) > 80:
        return None
    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError:
        return None

    def _eval_node(node: ast.AST) -> float | int:
        if isinstance(node, ast.Expression):
            return _eval_node(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_OPS:
            return _SAFE_OPS[type(node.op)](_eval_node(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPS:
            right = _eval_node(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("Exponent too large")
            return _SAFE_OPS[type(node.op)](_eval_node(node.left), right)
        raise ValueError("Unsupported expression")

    try:
        result = _eval_node(tree)
        if isinstance(result, float) and result.is_integer():
            return int(result)
        return round(result, 6) if isinstance(result, float) else result
    except Exception:
        return None


def _get_system_summary() -> str:
    os_name = f"{platform.system()} {platform.release()}"
    py_ver = platform.python_version()
    try:
        import psutil

        return f"Host OS: {os_name} | Python {py_ver} | CPU: {psutil.cpu_percent(interval=0.1)}% | Memory: {psutil.virtual_memory().percent}%."
    except ImportError:
        return f"Host OS: {os_name} | Python {py_ver} | CPU cores: {os.cpu_count() or 'N/A'}."


def _resolve_web_target(target: str) -> tuple[str, str]:
    clean = _strip_trailing_punct(target)
    lower = clean.lower()

    if lower in _KNOWN_SITES:
        return _KNOWN_SITES[lower], f"Opening {clean} ({_KNOWN_SITES[lower]})."

    if clean.startswith(("http://", "https://")) and is_valid_http_url(clean):
        return clean, f"Opening {clean}."

    if " " not in clean and _DOMAIN_PATTERN.match(clean):
        url = f"https://{clean}"
        return url, f"Opening {clean} ({url})."

    if lower.endswith((" video", " videos", " on youtube")) or "youtube" in lower:
        query = re.sub(r"\b(on youtube|youtube|videos?|play)\b", "", clean, flags=re.IGNORECASE).strip() or clean
        url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(query)}"
        return url, f"Searching YouTube for '{query}'."

    url = f"https://www.google.com/search?q={urllib.parse.quote_plus(clean)}"
    return url, f"Searching Google for '{clean}'."


def _run_ai_fallback(command: str, session_id: str, db_path: str | None) -> tuple[str, str, str]:
    reply, ai_status = generate_ai_response(command, session_id=session_id, db_path=db_path)
    return "AI_QUERY", reply, ai_status


def execute_command(
    raw_command: str,
    source: str = "web",
    session_id: str = "default",
    launch_browser: bool = False,
    db_path: str | None = None,
) -> dict[str, Any]:
    started = time.perf_counter()
    command = sanitize_text(raw_command, 400)
    if not command:
        return {
            "id": None,
            "command_text": "",
            "intent": "EMPTY",
            "response_text": "Please enter or speak a command.",
            "status": "ERROR",
            "action_url": "",
            "articles": [],
            "latency_ms": 0,
        }

    cmd_clean = _strip_trailing_punct(command)
    cmd_lower = cmd_clean.lower()
    intent = "AI_QUERY"
    response_text = ""
    status = "SUCCESS"
    action_url = ""
    articles: list[dict[str, Any]] = []

    if cmd_lower in {"help", "commands", "what can you do"} or "show commands" in cmd_lower:
        intent = "HELP"
        response_text = (
            "Available commands: 'open <site or topic>' (e.g., open github or open KL Rahul profile), "
            "'play <track>' (e.g., play skyfall), 'news' or 'tech news', 'remind me to <task>', "
            "'list tasks', 'time' / 'date', 'calculate <expression>', 'system status', "
            "or ask any question to Gemini AI."
        )
    elif any(kw in cmd_lower for kw in ("what time", "current time", "tell me the time")) or cmd_lower == "time":
        intent = "TIME_DATE"
        response_text = f"The current time is {datetime.now().strftime('%I:%M %p')}."
    elif any(kw in cmd_lower for kw in ("what date", "today's date", "what day is it")) or cmd_lower == "date":
        intent = "TIME_DATE"
        response_text = f"Today is {datetime.now().strftime('%A, %B %d, %Y')}."
    elif any(kw in cmd_lower for kw in ("system status", "system info", "diagnostics", "cpu usage", "memory usage")):
        intent = "SYSTEM_INFO"
        response_text = _get_system_summary()
    elif cmd_lower.startswith(("calculate ", "calc ", "compute ")) or re.fullmatch(
        r"(?:what is\s+)?[\d\s\+\-\*\/\%\(\)\.]+", cmd_lower
    ):
        expr = re.sub(r"^(calculate|calc|compute|what is)\s+", "", cmd_lower).strip()
        value = _safe_eval_math(expr)
        if value is not None:
            intent = "MATH"
            response_text = f"The result of {expr} is {value}."
        else:
            intent, response_text, status = _run_ai_fallback(cmd_clean, session_id, db_path)
    elif cmd_lower.startswith(("remind me to ", "add note ", "add task ", "create task ", "remember to ")):
        intent = "NOTE_CREATE"
        task_title = re.sub(
            r"^(remind me to|add note|add task|create task|remember to)\s+",
            "",
            cmd_clean,
            flags=re.IGNORECASE,
        ).strip()
        ok, msg, _ = create_note(task_title, details=f"Created via {source} command.", db_path=db_path)
        response_text = msg
        status = "SUCCESS" if ok else "ERROR"
    elif any(kw in cmd_lower for kw in ("list tasks", "show tasks", "list notes", "my reminders", "pending tasks")):
        intent = "NOTE_LIST"
        pending = list_notes(status="PENDING", db_path=db_path)
        if not pending:
            response_text = "You have no pending tasks or reminders."
        else:
            top_items = "; ".join(f"[{n['priority']}] {n['title']}" for n in pending[:5])
            response_text = f"You have {len(pending)} pending task(s): {top_items}."
    elif cmd_lower.startswith(("open ", "search ", "google ", "find ")):
        intent = "WEB_OPEN"
        target = re.sub(r"^(open|search|google|find)\s+(for\s+)?", "", cmd_clean, flags=re.IGNORECASE).strip()
        bookmark = find_bookmark(target, db_path=db_path)
        if bookmark:
            action_url = bookmark["url"]
            increment_play_count(bookmark["id"], db_path=db_path)
            response_text = f"Opening {bookmark['title']} ({action_url})."
        elif target:
            action_url, response_text = _resolve_web_target(target)
        else:
            status = "ERROR"
            response_text = "Please specify what site or topic you want to open."
    elif cmd_lower.startswith("play "):
        intent = "MEDIA_PLAY"
        song_query = _strip_trailing_punct(cmd_clean[5:])
        bookmark = find_bookmark(song_query, db_path=db_path)
        if bookmark:
            action_url = bookmark["url"]
            increment_play_count(bookmark["id"], db_path=db_path)
            response_text = f"Playing {bookmark['title']}."
        elif song_query:
            action_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(song_query)}"
            response_text = f"Searching YouTube to play '{song_query}'."
        else:
            available = ", ".join(b["alias"] for b in list_bookmarks(category="music", db_path=db_path)[:6])
            status = "NOT_FOUND"
            response_text = f"Specify a song name. Available shortcuts: {available or 'none'}."
    elif "news" in cmd_lower or "headlines" in cmd_lower:
        intent = "NEWS"
        category = next(
            (cat for cat in _NEWS_CATEGORIES if cat in cmd_lower or (cat == "technology" and "tech" in cmd_lower)),
            None,
        )
        news_res = fetch_top_headlines(category=category, limit=5)
        articles = news_res["articles"]
        if news_res["ok"] and articles:
            response_text = f"Top headlines: {' | '.join(art['title'] for art in articles[:3])}"
        else:
            status = "FALLBACK" if not news_res["ok"] else "SUCCESS"
            response_text = news_res["message"]
    else:
        intent, response_text, status = _run_ai_fallback(cmd_clean, session_id, db_path)

    if action_url and launch_browser and get_settings().open_browser_links:
        webbrowser.open(action_url)

    latency_ms = int((time.perf_counter() - started) * 1000)
    record_id = log_command(
        CommandRecord(
            id=None,
            command_text=command,
            intent=intent,
            response_text=response_text,
            source=source,
            status=status,
            latency_ms=latency_ms,
            action_url=action_url,
        ),
        db_path=db_path,
    )

    return {
        "id": record_id,
        "command_text": command,
        "intent": intent,
        "response_text": response_text,
        "source": source,
        "status": status,
        "action_url": action_url,
        "articles": articles,
        "latency_ms": latency_ms,
    }
