# OmniGraph AI — Project Overview

---

## What Is OmniGraph AI?

OmniGraph AI is a production-grade **Enterprise Knowledge Copilot** — an AI system that allows organizations to ask questions in plain English and get accurate, cited answers from their own internal documents.

Think of it as a private ChatGPT that only knows what your company has uploaded to it, always cites its sources, checks its own work, and escalates to a human when it is not confident.

---

## The Problem It Solves

### The knowledge access problem in enterprises

Every organization has accumulated years of knowledge trapped in documents — PDF reports, research papers, internal wikis, policy documents, technical specifications. When an employee needs information from this library, they face a painful process:

1. They do not know which document to look in
2. Search tools return full documents, not specific answers
3. Reading through dozens of pages takes hours
4. The person who originally wrote the document may no longer be available
5. Knowledge from multiple documents is never connected

Standard search engines (SharePoint, Confluence, Google Drive) match keywords — they return documents, not answers. If you ask "What is our policy on contract termination when the vendor misses SLA thresholds?" you get a list of documents to read manually.

### Why general-purpose AI (ChatGPT) does not solve this

Public LLMs like ChatGPT solve the "getting an answer" problem but introduce new problems:

- **They do not know your internal documents** — they were trained on public internet data only
- **They hallucinate** — they generate confident-sounding wrong answers when they do not know something
- **They cannot cite sources** — you cannot verify where the answer came from
- **They have a knowledge cutoff** — they do not know about events, documents, or policies created after their training date
- **Privacy and security risk** — sending proprietary documents to a public API leaks confidential data

### The gap OmniGraph AI fills

OmniGraph AI bridges the gap: it gives you the conversational AI experience (ask a question in plain English, get a direct answer) while using **only your organization's own documents**, with **full source citations**, and a **self-correction mechanism** that verifies every answer before returning it.

---

## The Core Idea: Corrective RAG (CRAG)

Standard Retrieval-Augmented Generation (RAG) works like this:
1. The user asks a question
2. The system retrieves the most similar document chunks from a vector database
3. The LLM reads those chunks and generates an answer

The problem: standard RAG is naive about retrieval quality. If the retrieved documents are irrelevant to the question, the LLM generates a hallucinated answer using bad context — and returns it with full confidence.

**Corrective RAG (CRAG) adds a self-check loop:**

1. The user asks a question
2. The system retrieves document chunks
3. **NEW: A grader evaluates each retrieved chunk — how relevant is this to the question? (0.0 to 1.0)**
4. **If the average relevance score is below 0.5 — the local documents are not helpful**
5. **Automatic fallback: query the live web (Tavily Search) for better context**
6. The LLM generates an answer from the best available context
7. **NEW: A verifier checks — is this answer actually grounded in the cited sources?**
8. If the verifier is not confident, the answer is flagged for human review

This loop makes the system self-correcting. It knows when it does not know — and it does something about it instead of hallucinating.

---

## System Architecture

OmniGraph AI is organized as a pipeline of specialized AI agents, orchestrated by LangGraph. Each agent has a specific job.

```
User Query
    │
    ▼
┌─────────────┐
│  Supervisor │  Routes the query: document research? data analysis? direct answer?
└──────┬──────┘
       │
       ▼
┌─────────────┐
│  Researcher │  Retrieves relevant chunks from Qdrant (vector DB) + Neo4j (graph DB)
└──────┬──────┘
       │
       ▼
┌─────────────────┐
│  CRAG Grader    │  Scores each chunk 0.0–1.0 for relevance to the query
└──────┬──────────┘
       │
       ├── avg score ≥ 0.5 ──────────────────────────────┐
       │                                                   │
       ▼ avg score < 0.5                                   │
┌─────────────┐                                            │
│  Web Search │  Falls back to Tavily live web search      │
└──────┬──────┘                                            │
       │                                                   │
       ▼                                                   ▼
┌─────────────┐
│   Analyst   │  Enriches context with graph knowledge (entity multi-hop traversal)
└──────┬──────┘
       │
       ▼
┌──────────────┐
│  Answer Node │  Generates the final answer with inline citations [1], [2], etc.
└──────┬───────┘
       │
       ▼
┌──────────────┐
│   Verifier   │  Checks: is every claim in the answer supported by cited sources?
└──────┬───────┘
       │
       ├── verified ──▶  Return answer to user
       │
       └── not verified ──▶  Flag for human review (HITL)
```

---

## Key Features

### 1. Document Ingestion Pipeline
Upload PDF or Markdown files. The ingestion pipeline:
- **Parses** the file (PDF page extraction, Markdown section splitting)
- **Chunks** the text into overlapping 512-token segments using LangChain's `RecursiveCharacterTextSplitter`
- **Embeds** each chunk using `all-MiniLM-L6-v2` (384-dimensional dense vectors)
- **Builds BM25 sparse vectors** for keyword matching
- **Stores** both vector types in Qdrant for hybrid search
- **Extracts entities** (people, orgs, locations, concepts) using spaCy and stores them in Neo4j

### 2. Hybrid Retrieval
When a question is asked, the system searches in three complementary ways simultaneously:

- **Dense vector search** — semantic similarity using the query embedding (finds conceptually related chunks even when exact words differ)
- **BM25 sparse search** — keyword matching (finds chunks with exact terminology matches)
- **Graph traversal** — multi-hop entity lookup in Neo4j (finds chunks connected through shared entities)

Results from all three are merged using **Reciprocal Rank Fusion (RRF)** — a ranking algorithm that rewards chunks that appear high in multiple independent rankings. The top results are then re-ranked using a cross-encoder model for precision.

### 3. Self-Correcting Answer Quality
Every answer goes through two quality gates:
- **CRAG grader**: Ensures the context being given to the LLM is actually relevant
- **Verifier**: Ensures the generated answer is actually grounded in the provided context (not hallucinated)

If either gate fails, the system either retrieves better context (web search) or escalates for human review.

### 4. Human-in-the-Loop (HITL) Review
When the verifier determines an answer is not well-grounded:
- The answer is stored in the HITL review queue in PostgreSQL
- A human reviewer can view the original question, the generated answer, and all sources
- The reviewer can approve the answer, correct it, or reject it
- Corrections are stored and can be used to improve future responses

### 5. Cost Prediction and Tracking
Before every query:
- An **XGBoost model** predicts the estimated API cost (in USD) based on query complexity, document count, and model selection
- After the query, the actual cost is computed from tokens used
- Both predicted and actual costs are stored in PostgreSQL per day
- The analytics dashboard shows daily cost trends and total spend

### 6. RAGAS Evaluation
After every query, the system automatically evaluates answer quality using three metrics:
- **Faithfulness**: Is every claim in the answer supported by retrieved context? (0.0 = hallucinated, 1.0 = fully grounded)
- **Answer Relevancy**: Does the answer directly address the question asked?
- **Context Precision**: Are the retrieved chunks actually useful for answering the question?

These scores are tracked over time in PostgreSQL. Drops in scores signal retrieval or generation quality problems before users notice.

### 7. Streaming Responses
The `/api/query/stream` endpoint streams the answer word-by-word using Server-Sent Events (SSE). The frontend displays the answer progressively as it is generated, giving a much more responsive user experience for long answers.

### 8. Analytics Dashboard
The frontend includes a real-time analytics dashboard showing:
- Total queries and cost per day/week/month
- Average RAGAS quality scores over time
- Document inventory and ingestion status
- Pending HITL review queue

---

## Data Flow — What Happens When You Upload a Document

```
User uploads PDF/Markdown via browser
    │
    ├──▶ File saved to disk (uploads/ folder)
    ├──▶ Document record created in PostgreSQL (status: "processing")
    ├──▶ HTTP 201 response returned to user immediately
    │
    └──▶ Background ingestion task begins:
            │
            ├── Parse file (extract text, preserve structure)
            ├── Split into ~512-token overlapping chunks
            ├── Tag metadata (page numbers, section headers, document ID)
            ├── Encode chunks as 384-dim dense embeddings (CPU, local)
            ├── Build BM25 sparse vectors for keyword search
            ├── Upsert all vectors into Qdrant collection
            ├── Extract entities with spaCy NER
            ├── Store document + chunk + entity graph in Neo4j (if available)
            └── Update document record in PostgreSQL (status: "ready", chunk_count: N)
```

---

## Data Flow — What Happens When You Ask a Question

```
User sends query: "What are the SLA thresholds in the vendor contract?"
    │
    ├──▶ XGBoost predicts estimated cost: $0.0001
    ├──▶ LangGraph pipeline starts
    │
    │  [Supervisor Node]
    │  LLM decides: this is a document_research query
    │
    │  [Researcher Node]
    │  Qdrant hybrid search → top 10 chunks (dense + BM25 + RRF + rerank)
    │  Neo4j graph traversal → related entity chunks
    │
    │  [CRAG Grader Node]
    │  LLM scores each chunk: [0.8, 0.7, 0.3, 0.1, ...]
    │  Average = 0.65 → above threshold → proceed with local context
    │  (If average < 0.5 → Tavily web search triggered instead)
    │
    │  [Analyst Node]
    │  Graph multi-hop query for key entities in the question
    │  Adds any additional related chunks from Neo4j
    │
    │  [Answer Node]
    │  LLM generates: "The SLA thresholds are 99.9% uptime [1] and
    │                  response time under 4 hours [2]..."
    │  Citations are inline references to source chunk IDs
    │
    │  [Verifier Node]
    │  LLM checks: "Is 99.9% uptime actually stated in source [1]?"
    │  Result: grounded = True, confidence = 0.95, hitl_required = False
    │
    ├──▶ Query log written to PostgreSQL (query, answer, tokens, cost, sources)
    ├──▶ Cost record updated in PostgreSQL
    ├──▶ RAGAS evaluation runs (faithfulness, relevancy, precision)
    └──▶ Response returned to user with answer + citations + sources + metadata
```

---

## What Makes This Different from a Simple RAG Chatbot

| Feature | Simple RAG | OmniGraph AI |
|---|---|---|
| Retrieval | Vector search only | Hybrid: dense + BM25 + graph traversal |
| Relevance check | None | CRAG grader scores every chunk |
| Bad retrieval | LLM hallucinates | Falls back to live web search |
| Answer verification | None | Verifier checks grounding |
| Low confidence | Returned as-is | Escalated to human review |
| Cost tracking | None | XGBoost prediction + actual tracking |
| Quality monitoring | None | RAGAS evaluation after every query |
| Agent coordination | Single chain | LangGraph state machine (8 nodes) |
| Multi-source retrieval | Documents only | Documents + web + knowledge graph |
| Observability | Logs only | LangSmith full trace per query |

---

## Who This Is Built For

**Primary users:**
- Knowledge workers who need fast answers from large document libraries
- Analysts who need to cross-reference information across multiple reports
- Compliance and legal teams who need precise, citable answers from policy documents
- Engineering teams who need to query technical documentation and specs

**The organization benefits:**
- Reduces time spent searching for information from hours to seconds
- Eliminates hallucination risk through the CRAG + verifier safety layers
- Creates a full audit trail of every question asked, every source used, and every answer given
- Enables continuous quality monitoring through RAGAS metrics
- Allows human oversight of low-confidence answers through the HITL queue

---

## Project Structure

```
OmniGraph AI/
│
├── backend/                    Python FastAPI backend
│   ├── agents/                 LangGraph multi-agent pipeline
│   │   ├── graph.py            Pipeline definition (nodes + edges + routing)
│   │   ├── state.py            AgentState TypedDict
│   │   ├── supervisor.py       Query routing agent
│   │   ├── crag.py             CRAG relevance grader + web search
│   │   └── workers/            Individual agent nodes
│   │       ├── researcher.py   Retrieval agent
│   │       ├── analyst.py      Graph enrichment agent
│   │       ├── answer.py       Answer generation agent
│   │       └── verifier.py     Answer verification agent
│   │
│   ├── api/routes/             REST API endpoints
│   │   ├── query.py            POST /api/query
│   │   ├── documents.py        POST /api/documents/upload, GET /api/documents
│   │   ├── analytics.py        GET /api/analytics/summary, /costs, /ragas
│   │   └── hitl.py             GET /api/review/pending, POST /approve, /correct
│   │
│   ├── database/               PostgreSQL layer
│   │   ├── models.py           SQLAlchemy ORM models
│   │   ├── session.py          psycopg2 sync session + asyncio.to_thread()
│   │   └── crud.py             Create/read/update operations
│   │
│   ├── ingestion/              Document processing pipeline
│   │   ├── pipeline.py         Orchestrates parse → chunk → embed → store
│   │   ├── chunker.py          RecursiveCharacterTextSplitter
│   │   ├── metadata_tagger.py  Adds document/page metadata to chunks
│   │   └── parsers/            File-type specific parsers (PDF, Markdown)
│   │
│   ├── retrieval/              Search layer
│   │   ├── vector_store.py     Qdrant hybrid search (dense + BM25)
│   │   ├── graph_store.py      Neo4j entity graph operations
│   │   ├── hybrid_retriever.py Combines vector + graph + reranker
│   │   └── reranker.py         Cross-encoder re-ranking
│   │
│   ├── ml/                     Machine learning
│   │   ├── trainer.py          XGBoost cost model training
│   │   ├── cost_model.py       Inference: predict query cost
│   │   └── feature_engineering.py  Feature extraction from query context
│   │
│   ├── evaluation/             Quality measurement
│   │   └── ragas_evaluator.py  RAGAS faithfulness/relevancy/precision
│   │
│   ├── config.py               Typed settings from .env (pydantic-settings)
│   └── main.py                 FastAPI app, lifespan startup, CORS
│
├── frontend/                   Next.js 14 frontend
│   ├── app/                    App Router pages and layouts
│   ├── components/             React UI components
│   └── lib/                    API client, utilities
│
├── models/                     Trained ML models
│   └── cost_model.pkl          Saved XGBoost cost predictor
│
├── uploads/                    Uploaded document files
├── docs/                       Agent graph visualization (PNG)
├── tests/                      pytest test suite
├── scripts/                    Utility scripts (seed data, etc.)
│
├── docker-compose.yml          Full stack orchestration
├── .env                        Environment variables (secrets, URLs)
├── requirements.txt            Python dependencies
│
├── HOW_TO_RUN.md               Step-by-step startup guide
├── TECH_STACK.md               All tools and why they were chosen
└── PROJECT_OVERVIEW.md         This file
```

---

## Limitations and Known Issues

### RAGAS on Python 3.14
The RAGAS evaluation library internally uses `asyncio.timeout()` in a way that is incompatible with Python 3.14's stricter task context requirements. Scores are always returned as 0.0. This does not affect any other functionality — queries, retrieval, ingestion, analytics, and HITL all work normally.

### Neo4j requires Docker or Neo4j Desktop
On this development machine, Neo4j is not running because Docker Desktop was not available during setup. When Neo4j is offline, the system gracefully skips graph traversal and falls back to vector-only retrieval. All other features are fully operational.

### Supervisor routing
The LLM supervisor routes queries to the correct pipeline path (document research, data analysis, direct answer). On some queries the LLM returns the route value in a format that requires regex fallback parsing. The system defaults to `document_research` in all ambiguous cases, which is the correct behavior for most enterprise knowledge queries.

---

## Future Improvements

- **Neo4j with Docker**: Running Docker Desktop would enable full knowledge graph capabilities — multi-hop entity traversal gives significantly better answers for relational questions ("What projects involve both Alice and the Q3 budget?")
- **RAGAS fix for Python 3.14**: As RAGAS updates its library to support Python 3.14's asyncio changes, evaluation scores will become functional
- **Multi-tenant support**: Separate Qdrant collections and PostgreSQL schemas per organization
- **Fine-tuned embeddings**: Domain-specific embedding models trained on organizational vocabulary for better retrieval precision
- **Feedback loop**: Using approved HITL corrections as fine-tuning data to improve the LLM over time
- **Streaming RAGAS**: Evaluating partial answers in real-time as tokens stream
- **Document versioning**: Tracking when documents are updated and re-indexing changed sections only
