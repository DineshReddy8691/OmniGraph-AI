# How to Run OmniGraph AI

Complete step-by-step guide to start every service and verify the system is working.

---

## Prerequisites

Make sure these are installed before you begin:

- Python 3.14 (already installed — used to build the project)
- Node.js 18+ and npm (for the Next.js frontend)
- PostgreSQL 15+ running locally on port 5432
- Git Bash or PowerShell terminal

---

## Step 1 — Start Qdrant (Vector Database)

Qdrant runs as a standalone binary on Windows (no Docker needed).

Open a terminal in the Qdrant folder and run:

```bash
cd "C:\Dinesh\qdrant"
.\qdrant.exe
```

Qdrant listens on **http://localhost:6333**

Verify it is running:
```bash
curl http://localhost:6333/collections
```
Expected: `{"result":{"collections":[...]},"status":"ok"}`

---

## Step 2 — Start Redis

Redis for Windows (tporadowski build) runs as a standalone binary.

```bash
cd "C:\Dinesh\Redis"
.\redis-server.exe
```

Redis listens on **localhost:6379**

Verify:
```bash
redis-cli ping
```
Expected: `PONG`

---

## Step 3 — Ensure PostgreSQL is Running

PostgreSQL should already be running as a Windows service. Verify:

```powershell
# Check service status
Get-Service postgresql*
```

If it is stopped:
```powershell
Start-Service postgresql-x64-15
```

Make sure the `omnigraph` database exists:
```bash
psql -U postgres -c "CREATE DATABASE omnigraph;" 2>nul || echo "Already exists"
```

PostgreSQL connection: `postgresql://postgres:Reddy$06@localhost:5432/omnigraph`

---

## Step 4 — Start the FastAPI Backend

Use PowerShell to start the backend as a detached process (this is important on Windows — do NOT use bash `&` as it does not properly detach the process):

```powershell
# Open PowerShell and run:
Set-Location "C:\Dinesh\OmniGraph AI"
$env:PYTHONIOENCODING = "utf-8"
Start-Process python `
  -ArgumentList "-m","uvicorn","backend.main:app","--host","0.0.0.0","--port","8000","--log-level","info" `
  -WorkingDirectory "C:\Dinesh\OmniGraph AI" `
  -WindowStyle Hidden `
  -PassThru
```

Backend listens on **http://localhost:8000**

Verify it is running:
```bash
curl http://localhost:8000/health
```
Expected: `{"status":"ok","version":"1.0.0"}`

The backend startup automatically:
- Creates all PostgreSQL tables (if they do not exist)
- Ensures the Qdrant collection exists
- Compiles the LangGraph pipeline
- Loads the XGBoost cost prediction model

---

## Step 5 — Start the Next.js Frontend

```bash
cd "C:\Dinesh\OmniGraph AI\frontend"
npm run dev
```

Frontend listens on **http://localhost:3000**

Open your browser at **http://localhost:3000**

---

## Step 6 — Train the Cost Model (First Run Only)

The XGBoost cost model is trained automatically on first backend startup. If you need to retrain it manually:

```bash
cd "C:\Dinesh\OmniGraph AI"
python -m backend.ml.trainer
```

The model saves to `models/cost_model.pkl`

---

## Verifying Everything Works

### Health check
```bash
curl http://localhost:8000/health
```

### Upload a document
```bash
curl -X POST http://localhost:8000/api/documents/upload \
  -F "file=@your_document.pdf"
```

### Ask a question
```bash
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"query": "What is retrieval-augmented generation?"}'
```

### Check analytics
```bash
curl http://localhost:8000/api/analytics/summary
```

### View API docs
Open **http://localhost:8000/docs** in your browser (Swagger UI)

---

## Restarting the Backend

If you need to restart after a code change:

```powershell
# Kill existing Python processes
Get-Process python* -ErrorAction SilentlyContinue | Stop-Process -Force

# Wait a moment
Start-Sleep -Seconds 2

# Start fresh
Set-Location "C:\Dinesh\OmniGraph AI"
$env:PYTHONIOENCODING = "utf-8"
Start-Process python `
  -ArgumentList "-m","uvicorn","backend.main:app","--host","0.0.0.0","--port","8000","--log-level","info" `
  -WorkingDirectory "C:\Dinesh\OmniGraph AI" `
  -WindowStyle Hidden
```

---

## Service Summary

| Service        | How to Start                          | Port  | Verify URL / Command          |
|----------------|---------------------------------------|-------|-------------------------------|
| Qdrant         | `.\qdrant.exe` in Qdrant folder       | 6333  | `curl localhost:6333/collections` |
| Redis          | `.\redis-server.exe` in Redis folder  | 6379  | `redis-cli ping`              |
| PostgreSQL     | Windows Service (auto-start)          | 5432  | `psql -U postgres -c "\l"`   |
| FastAPI        | PowerShell `Start-Process` (Step 4)   | 8000  | `curl localhost:8000/health`  |
| Next.js        | `npm run dev` in frontend folder      | 3000  | Open browser localhost:3000   |
| Neo4j          | Docker or Neo4j Desktop               | 7687  | Optional — skipped if offline |

---

## Environment Variables

All configuration is in the `.env` file in the project root. Key variables:

```
GROQ_API_KEY=your_groq_key
POSTGRES_URL=postgresql+psycopg://postgres:Reddy$06@localhost:5432/omnigraph
QDRANT_URL=http://localhost:6333
REDIS_URL=redis://localhost:6379
NEO4J_URI=bolt://localhost:7687
TAVILY_API_KEY=your_tavily_key
```

---

## Common Issues

**Backend starts but queries fail**
- Check Qdrant is running on port 6333
- Check your `GROQ_API_KEY` is valid in `.env`

**"Document not found" after upload**
- Always start the backend using PowerShell `Start-Process`, not bash `&`
- The bash `&` on Windows keeps old Python processes alive which use stale code

**Port 8000 already in use**
```powershell
Get-Process python* | Stop-Process -Force
```

**Frontend cannot reach backend**
- Check that `CORS_ORIGINS=["http://localhost:3000"]` is in `.env`
- Make sure the backend is running before starting the frontend
