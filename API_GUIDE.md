# VoxMind — Web, REST API & Command Reference Guide

All Web UI routes and JSON API endpoints share the unified `services/command_router.py` engine and SQLite persistence layer.

---

## 1. Web Command Center Routes (`routes/dashboard_routes.py`)

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Interactive Command Console, KPI metrics, recent executions, shortcuts & pending tasks |
| `POST` | `/command` | Server-side progressive fallback endpoint for submitting assistant commands |
| `POST` | `/conversation/clear` | Clears multi-turn AI conversation history for the `web` session |
| `GET, POST` | `/media` | Browse, filter, and add custom media streams or web shortcuts |
| `POST` | `/media/delete/<bookmark_id>` | Delete a saved media/web shortcut |
| `GET, POST` | `/notes` | View, filter, and create prioritized tasks and reminders |
| `POST` | `/notes/toggle/<note_id>` | Toggle task status between `PENDING` and `COMPLETED` |
| `POST` | `/notes/delete/<note_id>` | Delete a task |
| `GET` | `/history` | Search and filter command execution history by keyword or intent |
| `GET` | `/history/export` | Download filtered command execution history as RFC-4180 CSV |
| `GET, POST` | `/settings` | Update persistent runtime settings, inspect subsystem readiness, and view audit logs |

---

## 2. JSON REST API Endpoints (`routes/api_routes.py`)

| Method | Path | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Returns service health, KPI stats, and AI/News/Speech capability flags |
| `POST` | `/api/command` | Executes a natural-language command and persists telemetry |
| `POST` | `/api/voice-command` | Accepts audio (`multipart/form-data` or base64), transcribes via Gemini (`gemini-3.5-transcribe`), and executes command |
| `GET` | `/api/history` | Lists command execution records (`?limit=50&intent=AI_QUERY&q=...`) |
| `GET, POST` | `/api/media` | Lists bookmarks (`?category=music`) or creates a new bookmark |
| `DELETE` | `/api/media/<bookmark_id>` | Deletes a media/web bookmark |
| `GET, POST` | `/api/notes` | Lists tasks (`?status=PENDING`) or creates a new task |
| `PATCH, POST` | `/api/notes/<note_id>/toggle` | Toggles task status between `PENDING` and `COMPLETED` |
| `DELETE` | `/api/notes/<note_id>` | Deletes a task |
| `GET` | `/api/news` | Fetches NewsAPI headlines (`?country=in&category=technology&limit=5`) |
| `GET, POST` | `/api/settings` | Reads or updates persistent settings |
| `POST` | `/api/conversation/clear` | Clears stored multi-turn AI memory for `session_id` |

### Example `POST /api/command` Request & Response

```json
// Request
{
  "command": "calculate (48 * 12) / 3",
  "session_id": "web"
}
```

```json
// Response (200 OK)
{
  "status": "ok",
  "data": {
    "id": 1,
    "command_text": "calculate (48 * 12) / 3",
    "intent": "MATH",
    "response_text": "The result of (48 * 12) / 3 is 192.",
    "source": "api",
    "status": "SUCCESS",
    "action_url": "",
    "articles": [],
    "latency_ms": 2
  }
}
```

---

## 3. Supported Intent Classification (`services/command_router.py`)

| Intent | Trigger Patterns | Execution Behavior |
| :--- | :--- | :--- |
| `HELP` | `help`, `commands`, `what can you do` | Lists supported command categories |
| `TIME_DATE` | `time`, `what time`, `date`, `what day is it` | Returns formatted local time or calendar date |
| `SYSTEM_INFO` | `system status`, `diagnostics`, `cpu usage` | Reports OS, Python version, CPU%, and RAM% |
| `MATH` | `calculate <expr>`, `calc <expr>`, arithmetic expressions | Evaluates expression safely via Python `ast` |
| `NOTE_CREATE` | `remind me to <task>`, `add task <task>`, `add note <task>` | Persists new `PENDING` task in `notes_tasks` |
| `NOTE_LIST` | `list tasks`, `show tasks`, `my reminders` | Returns up to 5 pending tasks ordered by priority |
| `WEB_OPEN` | `open <alias_or_domain>` | Resolves saved shortcut or URL and optionally launches browser |
| `MEDIA_PLAY` | `play <alias_or_title>` | Matches saved track, increments `play_count`, returns URL |
| `NEWS` | `news`, `headlines`, `<category> news` | Queries `news_service.fetch_top_headlines()` |
| `AI_QUERY` | Any unmatched conversational prompt | Queries OpenAI GPT with recent session history (or offline fallback) |
