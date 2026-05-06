# OmniGraph AI — Enterprise Knowledge Copilot

A production-ready, stateful multi-agent RAG platform with Corrective RAG, LangGraph orchestration, and ML-powered cost intelligence.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Next.js 14)                    │
│  Chat UI ─── Documents ─── Analytics ─── HITL Review           │
└────────────────────────────┬────────────────────────────────────┘
                             │ HTTP / SSE
┌────────────────────────────▼────────────────────────────────────┐
│                      FASTAPI BACKEND                            │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │              LANGGRAPH AGENT PIPELINE                    │   │
│  │                                                         │   │
│  │  Supervisor ──► Researcher ──► CRAG Grader              │   │
│  │      │                            │                     │   │
│  │  Direct Answer              [score < 0.5]               │   │
│  │                                   │                     │   │
│  │                           Web Search (Tavily)           │   │
│  │                                   │                     │   │
│  │                           Analyst (Graph)               │   │
│  │                                   │                     │   │
│  │                           Answer Synthesizer            │   │
│  │                                   │                     │   │
│  │                           Verifier ──► HITL Queue       │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                 │
│  Ingestion: PDF/MD → Chunks → Qdrant + Neo4j                   │
│  ML Layer: XGBoost cost predictor                               │
│  Eval: RAGAS (faithfulness, relevancy, precision)               │
└──────────┬──────────┬──────────┬──────────┬─────────────────────┘
           │          │          │          │
        Qdrant     Neo4j    PostgreSQL    Redis
     (vectors)  (graph)   (audit logs)  (cache)
```

## Free API Keys Required

| Service | Where to get | Usage |
|---------|-------------|-------|
| **Groq** | [console.groq.com](https://console.groq.com) | LLM inference (llama3-70b) |
| **LangSmith** | [smith.langchain.com](https://smith.langchain.com) | Observability (optional) |
| **Tavily** | [app.tavily.com](https://app.tavily.com) | Web search fallback (optional) |

All other components (Qdrant, Neo4j, PostgreSQL, Redis, embeddings) run locally via Docker.

## Quick Start

### 1. Clone and configure

```bash
git clone <repo>
cd omnigraph-ai
cp .env.example .env
# Edit .env — add your GROQ_API_KEY at minimum
```

### 2. Start all services

```bash
docker-compose up -d
```

Services will start at:
- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs
- **Qdrant UI**: http://localhost:6333/dashboard
- **Neo4j Browser**: http://localhost:7474

### 3. Seed with sample documents (optional)

```bash
cd backend
pip install -r requirements.txt
python -m spacy download en_core_web_sm
cd ..
python scripts/seed_data.py
```

### 4. Train cost model

```bash
python scripts/train_cost_model.py --samples 2000
```

## Development Setup

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
uvicorn backend.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

### Tests

```bash
cd backend
pytest -v --cov=. --cov-report=term-missing
```

## Example Queries

Once you've uploaded some documents, try:

- "What is the main contribution of this paper?"
- "Compare the methods described in the uploaded documents."
- "What entities are mentioned most frequently?"
- "Summarize the key findings from all uploaded documents."
- "What does [specific term] mean according to the documents?"

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/documents/upload` | Upload PDF or Markdown |
| `GET` | `/api/documents` | List all documents |
| `DELETE` | `/api/documents/{id}` | Delete document |
| `POST` | `/api/query` | Ask a question |
| `GET` | `/api/query/stream` | SSE streaming query |
| `GET` | `/api/analytics/costs` | Cost records |
| `GET` | `/api/analytics/ragas` | RAGAS scores |
| `GET` | `/api/review/pending` | Pending HITL reviews |
| `POST` | `/api/review/{id}/approve` | Approve answer |
| `POST` | `/api/review/{id}/correct` | Correct answer |

## Agent Graph

The compiled LangGraph visualization is saved to `docs/agent_graph.png` on backend startup.

## Project Structure

```
omnigraph-ai/
├── docker-compose.yml          # All services
├── .env.example                # Environment template
├── backend/
│   ├── main.py                 # FastAPI entry point
│   ├── config.py               # Settings (pydantic-settings)
│   ├── agents/                 # LangGraph pipeline
│   │   ├── graph.py            # State machine definition
│   │   ├── state.py            # AgentState TypedDict
│   │   ├── supervisor.py       # Query routing
│   │   ├── crag.py             # Corrective RAG grader
│   │   └── workers/            # Researcher, Analyst, Verifier
│   ├── ingestion/              # PDF/MD parsing + chunking
│   ├── retrieval/              # Qdrant + Neo4j + reranker
│   ├── ml/                     # XGBoost cost prediction
│   ├── evaluation/             # RAGAS evaluator
│   ├── database/               # PostgreSQL ORM + CRUD
│   └── api/routes/             # FastAPI routes
├── frontend/
│   ├── app/                    # Next.js 14 App Router
│   └── components/             # Chat, Documents, Analytics, Review
└── scripts/
    ├── seed_data.py            # Download + ingest sample docs
    └── train_cost_model.py     # Train/retrain cost model
```

## Tech Stack

- **LLM**: Groq (llama3-70b-8192) — free tier
- **Embeddings**: sentence-transformers all-MiniLM-L6-v2 — local
- **Vector DB**: Qdrant with hybrid dense + BM25 search
- **Graph DB**: Neo4j Community with entity extraction
- **Agents**: LangGraph + LangChain
- **Backend**: FastAPI + SQLAlchemy + asyncpg
- **Storage**: PostgreSQL + Redis
- **ML**: XGBoost cost predictor + scikit-learn
- **Evaluation**: RAGAS (faithfulness, answer relevancy, context precision)
- **Frontend**: Next.js 14 + Tailwind CSS + shadcn/ui + Recharts
