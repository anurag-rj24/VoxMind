import re
from urllib.parse import urlparse

VALID_PRIORITIES = {"LOW", "MEDIUM", "HIGH"}
VALID_CATEGORIES = {"music", "web", "video", "productivity"}


def sanitize_text(value: str | None, max_length: int = 500) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value).strip()[:max_length]


def normalize_alias(alias: str | None) -> str:
    if not alias:
        return ""
    return re.sub(r"[^a-zA-Z0-9_-]+", "", alias.strip().lower())[:40]


def is_valid_http_url(url: str | None) -> bool:
    if not url:
        return False
    try:
        parsed = urlparse(url.strip())
        return parsed.scheme in {"http", "https"} and bool(parsed.netloc)
    except ValueError:
        return False


def _pick_valid(value: str | None, allowed: set[str], default: str, upper: bool) -> str:
    cleaned = (value or default).strip()
    normalized = cleaned.upper() if upper else cleaned.lower()
    return normalized if normalized in allowed else default


def normalize_priority(priority: str | None) -> str:
    return _pick_valid(priority, VALID_PRIORITIES, "MEDIUM", upper=True)


def normalize_category(category: str | None) -> str:
    return _pick_valid(category, VALID_CATEGORIES, "music", upper=False)
