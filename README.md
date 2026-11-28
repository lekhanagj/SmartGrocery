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

## Viewing Logs

To debug issues or monitor the application, here is where you can find the logs for each component:

### Backend Logs
Because the backend is started via `start.ps1`, its output is automatically saved to the `logs/` folder.

To view the most recent backend activity (e.g., API requests, errors, AI timeouts), run this from the project root:
```powershell
Get-Content .\backend\logs\*.log -Tail 20
```

To watch the logs live in real-time while you click around the app, use the `-Wait` flag:
```powershell
Get-Content .\backend\logs\*.log -Wait -Tail 5
```

### Frontend Logs
The frontend (React/Vite) does not write to a file by default. To see frontend logs:
1. Ensure the frontend is running in a terminal via `.\start.ps1` (inside the `frontend` folder).
2. Look at the terminal window for compilation errors or warnings.
3. For browser-specific errors (like CORS or failed network requests), press **F12** in your browser to open Developer Tools and check the **Console** or **Network** tabs.

### Check Running Ports
If you need to verify that both servers are currently running, open PowerShell and run:
```powershell
Get-NetTCPConnection -LocalPort 5173, 8000 -State Listen | Select-Object LocalPort, OwningProcess
```
- Port `5173` is the React frontend.
- Port `8000` is the FastAPI backend.
```

---

### 3. Save and Push

Once you save the file, run your standard 3 commands to push the update to GitHub:

```powershell
git add .
git commit -m "docs: add logging instructions to README"
git push
```
Here is the exact block to add to your `README.md`. It covers both the backend and frontend start/stop commands, including the multi-terminal tip so anyone reading it understands why Vite holds the terminal.

Paste this right above the `## License` section (below the logs section we just added):


## Start & Stop Commands

To run the full application, you need **two separate terminals** (one for the backend, one for the frontend). 

### 1. Backend (FastAPI)
Open a terminal, navigate to the `backend` folder, and run:

**To Start:**
```powershell
cd backend
venv\Scripts\activate
.\start.ps1
```
*(This runs Uvicorn in the background and logs output to `backend\logs\`.)*

**To Stop:**
```powershell
cd backend
.\stop.ps1
```

---

### 2. Frontend (React/Vite)
Open a **second** terminal window (leave the backend running), navigate to the `frontend` folder, and run:

**To Start:**
```powershell
cd frontend
.\start.ps1
```
*(Note: This runs `npm run dev` in the foreground. The terminal will stay "stuck" showing Vite output—this is normal. Leave this window open. Press `Ctrl+C` to stop it, or use the stop command below in a separate terminal.)*

**To Stop:**
If you want to stop the frontend from a different terminal (or if the Vite terminal is unresponsive):
```powershell
cd frontend
.\stop.ps1
```

---

### Quick Port Check
To verify both servers are running correctly, open a third terminal and run:
```powershell
Get-NetTCPConnection -LocalPort 5173, 8000 -State Listen | Select-Object LocalPort, OwningProcess
```
- `5173` = React Frontend
- `8000` = FastAPI Backend

Also to run fronte end on background
Start-Process powershell -ArgumentList "-NoExit", "-Command", "npm run dev"

## License

Academic project — MIT for personal/educational use.
