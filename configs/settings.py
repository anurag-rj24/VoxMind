import os
from dataclasses import dataclass
from utils.env_loader import load_env_file

load_env_file()

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "data", "voxmind.db")


def _is_real_key(value: str, placeholder: str) -> bool:
    return bool(value and value != placeholder)


@dataclass(frozen=True)
class AppSettings:
    app_name: str
    app_tagline: str
    secret_key: str
    port: int
    debug: bool
    db_path: str
    ai_provider: str
    gemini_api_key: str
    gemini_model: str
    gemini_transcribe_model: str
    openai_api_key: str
    openai_model: str
    news_api_key: str
    news_country: str
    wake_words: tuple[str, ...]
    tts_engine: str
    open_browser_links: bool

    @property
    def has_gemini_key(self) -> bool:
        return _is_real_key(self.gemini_api_key, "your_gemini_api_key_here")

    @property
    def has_openai_key(self) -> bool:
        return _is_real_key(self.openai_api_key, "your_openai_api_key_here")

    @property
    def has_ai_key(self) -> bool:
        return self.has_gemini_key or self.has_openai_key

    @property
    def has_news_key(self) -> bool:
        return _is_real_key(self.news_api_key, "your_news_api_key_here")


def get_settings() -> AppSettings:
    raw_wake = os.environ.get("WAKE_WORDS", "voxmind,assistant,hello")
    return AppSettings(
        app_name="VoxMind",
        app_tagline="Intelligent Voice & Desktop Automation Platform",
        secret_key=os.environ.get("FLASK_SECRET_KEY", "voxmind_dev_secret_change_in_prod"),
        port=int(os.environ.get("PORT", "5000")),
        debug=os.environ.get("FLASK_DEBUG", "false").lower() == "true",
        db_path=os.environ.get("VOXMIND_DB_PATH", DEFAULT_DB_PATH),
        ai_provider=os.environ.get("AI_PROVIDER", "auto").lower(),
        gemini_api_key=os.environ.get("GEMINI_API_KEY", ""),
        gemini_model=os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        gemini_transcribe_model=os.environ.get("GEMINI_TRANSCRIBE_MODEL", "gemini-3.5-transcribe"),
        openai_api_key=os.environ.get("OPENAI_API_KEY", ""),
        openai_model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        news_api_key=os.environ.get("NEWS_API_KEY", ""),
        news_country=os.environ.get("NEWS_COUNTRY", "in"),
        wake_words=tuple(w.strip().lower() for w in raw_wake.split(",") if w.strip()),
        tts_engine=os.environ.get("TTS_ENGINE", "gtts").lower(),
        open_browser_links=os.environ.get("OPEN_BROWSER_LINKS", "true").lower() == "true",
    )
