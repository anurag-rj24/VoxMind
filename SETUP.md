# VoxMind — Installation & Setup Guide

Follow these steps to configure and run VoxMind locally as a Web Command Center, REST API, Interactive CLI, or Voice Assistant.

---

## 1. Prerequisites

- **Python** 3.10 or higher (`python --version`)
- **Git** (optional, for cloning)
- **Microphone & Speakers** (only required if running hands-free Voice Mode; Web UI and CLI work without audio hardware)

---

## 2. Install Dependencies

From the project root directory, create a virtual environment and install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> **Note (Windows Audio)**: If installing `PyAudio` for microphone input on Windows, run `pip install pyaudio`. If microphone hardware is unavailable, VoxMind automatically falls back to Interactive CLI Mode (`python main.py --mode cli`) and Web Command Center (`python app.py`).

---

## 3. Configure Environment Variables

Copy `.env.example` to `.env` and insert your optional API keys:

```powershell
Copy-Item .env.example .env
```

Example `.env`:

```env
FLASK_SECRET_KEY=replace_with_a_strong_random_secret
PORT=5000
FLASK_DEBUG=false

VOXMIND_DB_PATH=data/voxmind.db

AI_PROVIDER=auto
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_TRANSCRIBE_MODEL=gemini-3.5-transcribe

OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4o-mini

NEWS_API_KEY=your_news_api_key_here
NEWS_COUNTRY=in

WAKE_WORDS=voxmind,assistant,hello
TTS_ENGINE=gtts
OPEN_BROWSER_LINKS=true
```

---

## 4. Initialize Database Schema & Seed Data

Run the idempotent schema initializer to create the SQLite database (`data/voxmind.db`) and seed default media shortcuts, web bookmarks, sample tasks, and settings:

```powershell
python -m utils.init_schema
```

---

## 5. Run the Application

### Option A: Web Command Center & REST API (Recommended)

```powershell
python app.py
```

Open **http://127.0.0.1:5000** in your browser.

### Option B: Voice / Interactive CLI Assistant

```powershell
# Auto-detects microphone; falls back to interactive CLI if unavailable
python main.py

# Force Interactive CLI mode
python main.py --mode cli

# Execute a single command and exit
python main.py --command "calculate 25 * 4"
```

---

## 6. Run the Automated Test Suite

Verify all services, intent routing, database operations, and Flask API endpoints:

```powershell
python -m unittest discover -s tests -v
```

---

## 7. Docker Deployment (Production)

Build and launch the containerized Flask + Gunicorn service with persistent SQLite storage:

```powershell
docker compose up -d --build
```

Access the portal at **http://127.0.0.1:5000**. To stop the container:

```powershell
docker compose down
```
