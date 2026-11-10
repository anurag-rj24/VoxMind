# VoxMind — Intelligent Voice & Desktop Automation Platform

A modular AI voice assistant, task automation engine, and web command center built with **Python, Flask, SQLite, Google Gemini (`google-genai`), and SpeechRecognition**. VoxMind unifies hands-free voice control, an interactive browser dashboard, a JSON REST API, persistent task/media management, and multi-turn conversational AI under a clean layered architecture.

---

## Project Overview (For Non-Technical Readers)

Most beginner voice assistants are single-use scripts that forget everything once closed, fail without a microphone, and mix audio hardware logic with business rules. **VoxMind** transforms that concept into a reliable everyday productivity platform usable in three ways — **by Voice**, **in the Terminal**, or **through a Web Browser**:

- **Natural Command Execution**: Ask questions, check the time or date, run safe calculations, inspect computer health (CPU/memory), or fetch live news headlines in plain English.
- **Media & Web Shortcut Hub**: Save custom YouTube streams, music playlists, or frequently visited websites under short voice aliases (such as `play skyfall` or `open github`) and track usage counts.
- **Voice-to-Task Reminders**: Say or type `"remind me to review pull requests"` to save prioritized tasks directly into a persistent workspace where they can be tracked and completed.
- **Multi-Turn AI & Voice Intelligence**: Powered by **Google Gemini (`gemini-3.8-flash` & `gemini-3.5-transcribe`)** with optional OpenAI fallback and short-term conversation memory, while continuing to run local automation tools offline without external API keys.
- **Full Audit & History Ledger**: Every command, intent classification, response, and latency measurement is recorded and searchable, with one-click CSV export.

---

## Architecture (For Technical Reviewers)

VoxMind follows a **Modular Layered Architecture** separating entrypoints, configuration, HTTP middlewares, route modules, domain models, business services, database persistence, and presentation templates:

1. **Dual Entrypoints (`app.py`, `main.py`)**: `app.py` serves the Flask Web Command Center and REST API; `main.py` runs the wake-word Voice loop (`SpeechRecognition` + `gTTS`/`pyttsx3`) with automatic Interactive CLI fallback. Both share the exact same `CommandRouter` service layer.
2. **Configuration (`configs/`)**: Environment-driven runtime configuration (`AppSettings`) covering Flask server options, SQLite path, OpenAI model selection, NewsAPI country, wake words, and TTS engine.
3. **Middlewares (`middlewares/`)**: Injects global subsystem readiness indicators into templates (`request_middleware.py`) and enforces uniform JSON/HTML `404`/`500` responses (`error_middleware.py`).
4. **Routes (`routes/`)**: Domain-separated HTTP controllers for the Web UI (`dashboard_routes.py`) and JSON endpoints (`api_routes.py`).
5. **Models & Services (`models/`, `services/`)**: Dataclass domain entities (`CommandRecord`, `MediaBookmark`, `NoteTask`, `AuditEntry`) and dedicated services for intent routing (`command_router.py`), OpenAI chat memory (`ai_service.py`), TTS/STT (`speech_service.py`), NewsAPI (`news_service.py`), media bookmarks (`media_service.py`), tasks (`notes_service.py`), and telemetry (`audit_service.py`).
6. **Utilities & Database (`database/`, `utils/`)**: Thread-safe SQLite connection manager (`connection.py`), idempotent schema bootstrapper and seeder (`init_schema.py`), zero-dependency `.env` loader (`env_loader.py`), input validators (`validators.py`), and CSV exporter (`export_helper.py`).

### Directory Structure

```text
VoxMind/
├── app.py                      # Flask application factory & Web Command Center entrypoint
├── main.py                     # Wake-word Voice & Interactive CLI assistant entrypoint
├── requirements.txt            # Core web, AI, and speech dependencies
├── .env.example                # Environment variable template
├── README.md                   # Project overview & technical architecture
├── SETUP.md                    # Local installation, voice setup & Docker guide
├── API_GUIDE.md                # Web UI, REST API & voice command reference
├── configs/
│   └── settings.py             # Environment-aware application settings
├── database/
│   └── connection.py           # Thread-safe SQLite connection & transaction context
├── middlewares/
│   ├── request_middleware.py   # Global template context & subsystem status flags
│   └── error_middleware.py     # Uniform JSON & HTML 404/500 handlers
├── models/
│   └── entities.py             # Typed domain dataclasses
├── routes/
│   ├── dashboard_routes.py     # Web Console, Media, Tasks, History & Settings routes
│   └── api_routes.py           # JSON REST API (/api/*)
├── services/
│   ├── command_router.py       # Intent parser, AST math evaluator & unified dispatcher
│   ├── ai_service.py           # OpenAI GPT client with SQLite conversation memory
│   ├── speech_service.py       # SpeechRecognition STT & gTTS/pyttsx3 TTS pipeline
│   ├── news_service.py         # NewsAPI headline client with stdlib HTTP fallback
│   ├── media_service.py        # Persistent media & web shortcut CRUD
│   ├── notes_service.py        # Task & reminder CRUD service
│   └── audit_service.py        # Command telemetry, KPI aggregation & audit trail
├── utils/
│   ├── init_schema.py          # Idempotent SQLite schema initializer & seeder
│   ├── env_loader.py           # .env loader with pure-Python fallback
│   ├── validators.py           # URL, alias, priority & text sanitization helpers
│   ├── export_helper.py        # RFC-4180 CSV exporter
│   └── docker_boot.py          # Container startup & Gunicorn launcher
├── templates/                  # Accessible semantic Jinja2 UI views
├── static/                     # Dark/Light theme CSS & Web Speech API client JS
└── tests/                      # Unit & Flask integration test suite
```

### Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    COMMAND_HISTORY {
        int id PK
        string command_text
        string intent
        string response_text
        string source
        string status
        int latency_ms
        string action_url
        timestamp created_at
    }

    MEDIA_BOOKMARKS {
        int id PK
        string alias UK
        string title
        string url
        string category
        int play_count
        timestamp created_at
    }

    NOTES_TASKS {
        int id PK
        string title
        string details
        string priority
        string status
        string due_date
        timestamp created_at
    }

    CONVERSATION_MESSAGES {
        int id PK
        string session_id
        string role
        string content
        timestamp created_at
    }

    AUDIT_LOGS {
        int id PK
        string actor
        string action
        string resource
        string description
        timestamp created_at
    }

    SYSTEM_SETTINGS {
        string setting_key PK
        string setting_value
        timestamp updated_at
    }
```

### Request & Command Flow Architecture

```mermaid
classDiagram
    class Entrypoints {
        +app.create_app()
        +main.run_voice_loop()
        +main.run_cli_loop()
    }
    class CommandRouter {
        +execute_command(raw_command, source, session_id)
    }
    class DomainServices {
        +ai_service.generate_ai_response()
        +media_service.find_bookmark()
        +notes_service.create_note()
        +news_service.fetch_top_headlines()
        +speech_service.speak()
    }
    class PersistenceLayer {
        +db_session()
        +audit_service.log_command()
        +audit_service.log_event()
    }

    Entrypoints --> CommandRouter : dispatches commands
    CommandRouter --> DomainServices : routes by intent
    DomainServices --> PersistenceLayer : reads/writes SQLite
    CommandRouter --> PersistenceLayer : logs latency & telemetry
```

---

## Technology Stack

- **Backend**: Python 3.12+, Flask 3.0.3, Gunicorn 23.0.0
- **Database**: SQLite 3 (WAL/FK-ready transactional persistence via `database/connection.py`)
- **AI & External Integrations**: OpenAI Chat Completions (`gpt-4o-mini` configurable), NewsAPI Top Headlines
- **Voice & Audio**: `SpeechRecognition` (Google STT), `gTTS` + `pygame` (with safe temp-file cleanup), offline `pyttsx3` fallback, and browser Web Speech API
- **Frontend**: Semantic HTML5/Jinja2 templates, responsive Dark/Light CSS design system, accessible ARIA live regions, and CSV export
- **Testing & Deployment**: Python `unittest` suite, Docker (`Dockerfile`), Docker Compose (`docker-compose.yml`), and PaaS `Procfile`

---

## Deployment (Docker & Cloud-Ready)

VoxMind is containerized and ready for single-command local or cloud deployment:

- **Docker Compose (`voxmind-web` with persistent `voxmind_data` volume)**:
  ```powershell
  docker compose up -d --build
  ```
  `utils/docker_boot.py` initializes the SQLite schema and default shortcuts automatically on first startup and launches Gunicorn on port `5000`.
- **Cloud / PaaS Ready (`Procfile`)**: Supports `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2` for Render, Railway, Fly.io, or VPS deployments.

---

## Documentation & Setup

- **[Installation & Setup Guide](./SETUP.md)** — Prerequisites, `.env` configuration, schema initialization, Voice/CLI usage, and Docker setup.
- **[Route, API & Command Reference](./API_GUIDE.md)** — Complete breakdown of Web UI views, JSON REST endpoints, and supported voice/text intents.

### Quick Command Reference

| Example Command | Detected Intent | Action |
| :--- | :--- | :--- |
| `open github` | `WEB_OPEN` | Resolves saved bookmark or domain and returns/opens URL |
| `play skyfall` | `MEDIA_PLAY` | Looks up saved media stream, increments play counter, launches track |
| `news` / `tech news` | `NEWS` | Fetches live headlines via NewsAPI or Google News RSS fallback |
| `remind me to deploy API` | `NOTE_CREATE` | Creates a persistent task in `notes_tasks` |
| `list tasks` | `NOTE_LIST` | Summarizes current pending tasks ordered by priority |
| `calculate (48 * 12) / 3` | `MATH` | Evaluates arithmetic safely via Python AST parser |
| `system status` | `SYSTEM_INFO` | Reports host OS, Python runtime, CPU, and memory usage |
| `Explain REST vs GraphQL` | `AI_QUERY` | Sends multi-turn context to Google Gemini / OpenAI (or reports offline mode) |

---

## Screenshots (Sample Preview)

### Command Console (Voice & AI Assistant)
![VoxMind Command Console](./docs/screenshots/command-console.jpg)

### Media & Web Shortcuts Manager
![VoxMind Media and Web Shortcuts](./docs/screenshots/media-shortcuts.png)

### Execution History Ledger
![VoxMind Execution History](./docs/screenshots/execution-history.jpg)

### Settings & Audit Telemetry
![VoxMind Settings and Audit](./docs/screenshots/settings-audit.png)
