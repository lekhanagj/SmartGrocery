# SmartGrocery

> AI-powered pantry management with deterministic expiry tracking and an LLM cooking assistant.

SmartGrocery is a full-stack application that helps reduce household food waste by tracking grocery inventory, computing expiry risk deterministically, and using a locally-hosted LLM (Qwen2.5 via Ollama) to suggest recipes that prioritise ingredients about to expire.

## Architecture

```text
React (Vite)  ->  FastAPI  ->  SQLite
                    |
                    +->  Ollama (Qwen2.5:7B)  ->  natural-language suggestions
```

**Design principle:** *Python computes, the LLM narrates.* All dates, quantities, and expiry classifications are computed deterministically in Python. The LLM only generates natural-language responses from a prompt injected with real database content — so responses are grounded and cannot hallucinate items that aren't in the pantry.

## Features

- Grocery CRUD with expiry classification (`expired` / `urgent` / `soon` / `fresh`)
- Grounded AI chat: answers questions about the real inventory
- Deterministic expiring-items list + LLM-generated cooking suggestions
- React dashboard with colour-coded status badges and "AI is thinking..." feedback

## Prerequisites

- Python 3.10+
- Node.js 18+
- Ollama (https://ollama.com/) with `qwen2.5:7b-instruct` pulled

## Setup

### 1. Backend

```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
python seed.py          # populate demo data
uvicorn main:app --reload
```

Backend runs at **http://127.0.0.1:8000** — Swagger docs at `/docs`.

### 2. Ollama

```bash
ollama pull qwen2.5:7b-instruct
ollama serve    # usually starts automatically
```

Slower machines: swap to `qwen2.5:3b-instruct` — edit `OLLAMA_MODEL` in `backend/main.py`.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at **http://localhost:5173**.

## Verifying "no hallucination"

Ask the AI about an item you don't have:

> *"How much broccoli do I have?"*

A correct system responds: *"I don't have any broccoli in the pantry."* — proving responses are grounded in real DB state, not invented.

## Project structure

```text
SmartGrocery/
+-- backend/
|   +-- main.py            # FastAPI app, routes, LLM integration
|   +-- models.py          # SQLAlchemy models
|   +-- database.py        # DB engine + session
|   +-- seed.py            # Demo data loader
|   +-- requirements.txt
|   +-- start.ps1          # Windows convenience launcher
+-- frontend/
    +-- src/App.jsx        # Entire UI (Inventory / Chat / Dashboard)
    +-- package.json
```

## License

Academic project — MIT for personal/educational use.