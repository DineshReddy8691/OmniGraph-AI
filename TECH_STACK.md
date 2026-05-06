# OmniGraph AI — Technology Stack

Every tool, library, and service used in this project, with the reason each one was chosen.

---

## Language & Runtime

### Python 3.14
**Used for:** The entire backend — API, agents, ingestion, ML, evaluation.

**Why:** Python is the dominant language in the AI/ML ecosystem. Every major AI library (LangChain, LangGraph, Hugging Face, XGBoost, RAGAS) has first-class Python support. Python 3.14 was used because it is the version already installed on the development machine.

**Challenge solved:** Python 3.14 introduced breaking changes to `asyncio` (the `asyncio.timeout()` function now requires being inside a running Task, and the old event loop policy API was deprecated). All database drivers and async patterns were adapted specifically for 3.14 compatibility.

### Node.js 18+ / npm
**Used for:** Running the Next.js frontend.

**Why:** Node.js is the standard runtime for Next.js. Version 18+ is the LTS release supported by Next.js 14.

---

## Backend Framework

### FastAPI
**Used for:** REST API server, routing, request/response validation, dependency injection.

**Why:** FastAPI is the fastest Python web framework for building APIs. It auto-generates OpenAPI/Swagger documentation, uses Pydantic models for validation, supports async handlers natively, and has a clean dependency injection system (`Depends`). Its `BackgroundTasks` system is used to run document ingestion without blocking the HTTP response.

### Uvicorn
**Used for:** ASGI server that runs the FastAPI application.

**Why:** Uvicorn is the recommended production ASGI server for FastAPI. It is built on `uvloop` and `httptools` for high performance. It handles HTTP/1.1 connections and routes requests into the FastAPI application.

### Pydantic / pydantic-settings
**Used for:** Request/response schema validation and loading environment variables from `.env`.

**Why:** Pydantic enforces data types at runtime so invalid API inputs fail immediately with clear error messages. `pydantic-settings` reads the `.env` file and maps variables to a typed `Settings` class — all configuration is validated at startup, not at runtime.

---

## AI / LLM

### Groq API — llama-3.3-70b-versatile
**Used for:** All LLM inference — supervisor routing, answer generation, verification, CRAG grading, entity extraction.

**Why:** Groq provides the fastest LLM inference available today through its custom LPU (Language Processing Unit) hardware. The `llama-3.3-70b-versatile` model gives strong reasoning quality comparable to GPT-4 class models, at zero cost on the free tier. Speed matters here because the pipeline runs multiple sequential LLM calls per query — slow inference would make the system unusable.

**Previous model:** `llama3-70b-8192` was the original choice but was decommissioned by Groq in early 2026. Migrated to `llama-3.3-70b-versatile`.

### LangChain / LangChain-Groq
**Used for:** LLM wrappers, prompt templates, output parsers, tool definitions.

**Why:** LangChain provides a consistent interface to swap LLM providers without rewriting agent logic. `langchain-groq` wraps the Groq API in the `ChatGroq` class so it works with the entire LangChain ecosystem including LangGraph.

### LangGraph
**Used for:** The multi-agent pipeline — state machine orchestration across 8 nodes.

**Why:** LangGraph is purpose-built for stateful, multi-step agent workflows. It models the pipeline as a directed graph where each node is an agent function and edges define conditional routing. The `AgentState` TypedDict flows through every node, accumulating results. This makes it easy to add nodes, change routing conditions, and inspect intermediate state. Alternative: plain Python function chains — but those cannot handle cycles (retries) or conditional branching cleanly.

**Pipeline nodes:** `supervisor → researcher → crag_grader → (web_search) → analyst → answer → verifier → END`

---

## Retrieval & Vector Search

### Qdrant
**Used for:** Storing and searching document embeddings (dense + sparse hybrid).

**Why:** Qdrant is the best open-source vector database for hybrid search. It natively supports both dense vectors (semantic similarity) and sparse vectors (BM25 keyword matching) in a single collection, and merges them using Reciprocal Rank Fusion (RRF) at query time. Alternatives like Pinecone are cloud-only. Chroma does not support sparse vectors natively. Weaviate is heavier to operate.

**Running mode:** Standalone binary on Windows (no Docker required).

**Collection config:** `dense` vector (384-dim COSINE) + `sparse` vector (BM25 approximate).

### Sentence Transformers — all-MiniLM-L6-v2
**Used for:** Converting document chunks and queries into 384-dimensional dense embedding vectors.

**Why:** `all-MiniLM-L6-v2` is one of the most efficient sentence embedding models available. At 384 dimensions it is small enough to run on CPU in milliseconds while delivering strong semantic similarity performance. It runs locally — no API call needed, no latency, no cost. The model is downloaded automatically from Hugging Face on first use.

### Cross-Encoder — ms-marco-MiniLM-L-6-v2
**Used for:** Re-ranking retrieved chunks by relevance before passing to the LLM.

**Why:** Bi-encoder models (like MiniLM) retrieve by approximate similarity — fast but imprecise. Cross-encoders read the query and document together, giving much more accurate relevance scores. Running the cross-encoder only on the top-K retrieved chunks (not the full corpus) keeps latency acceptable. This two-stage retrieve-then-rerank architecture is the industry standard for production RAG.

### Tavily Search API
**Used for:** Web search fallback when local document retrieval is insufficient.

**Why:** Tavily is a search API built specifically for AI agents. It returns clean, structured results (title, URL, text snippet) without JavaScript rendering issues. The CRAG grader triggers Tavily automatically when the average relevance score of retrieved docs falls below 0.5. The free tier allows 1000 searches per month. Alternative: Google Search API, but that requires a paid plan and returns noisier results.

---

## Corrective RAG (CRAG)

### Custom CRAG Grader (`backend/agents/crag.py`)
**Used for:** Scoring each retrieved document for relevance and deciding whether to fall back to web search.

**Why this approach:** Standard RAG blindly uses whatever documents are retrieved, even if they are completely unrelated to the query. CRAG adds a self-correction step: the LLM scores every retrieved doc from 0.0 to 1.0. If the average score is below the `relevance_threshold` (default 0.5), the system discards the local results and queries Tavily instead. This dramatically reduces hallucination from irrelevant context.

---

## Graph Database

### Neo4j
**Used for:** Storing entity relationships extracted from documents, enabling multi-hop graph traversal.

**Why:** Knowledge graphs capture relationships that vector search misses. Example: "What documents mention both 'CRAG' and 'LangGraph'?" is a graph query, not a similarity query. Neo4j is the leading graph database with a mature Python driver (`neo4j`). Entities are extracted from chunks using spaCy NER and stored as nodes; documents and chunks are connected by edges.

**Status in this deployment:** Neo4j is offline (requires Docker or Neo4j Desktop). The system gracefully skips all graph operations and falls back to vector-only retrieval when Neo4j is unavailable.

---

## Databases & Persistence

### PostgreSQL 15+
**Used for:** Storing query logs, document records, evaluation scores, cost records, HITL reviews.

**Why:** PostgreSQL is the most reliable open-source relational database. Structured data like query history, costs, and review queues belong in a relational DB — not a document store. The schema uses proper foreign keys and indexes for efficient analytics queries.

**Driver:** `psycopg2` (synchronous) — chosen over `psycopg3` and `asyncpg` because both async drivers had incompatibilities with Python 3.14's changed `asyncio` event loop model. Sync calls are wrapped in `asyncio.to_thread()` to keep the FastAPI event loop unblocked.

### SQLAlchemy 2.x
**Used for:** ORM (Object-Relational Mapper) — maps Python classes to PostgreSQL tables.

**Why:** SQLAlchemy gives type-safe database interactions. Models are defined as Python classes (`Document`, `QueryLog`, `Evaluation`, etc.) and SQLAlchemy generates the correct SQL. `Base.metadata.create_all()` creates tables automatically on startup. Raw SQL would work but is harder to maintain and refactor.

### Redis
**Used for:** Session caching and rate limiting.

**Why:** Redis is the standard in-memory data store for caching. Frequently repeated queries can be cached to avoid re-running the full pipeline. Redis also enables rate limiting — preventing a single user from exhausting the Groq API quota. Running as a Windows binary (tporadowski build).

---

## Document Processing

### PyMuPDF (fitz)
**Used for:** Extracting text from PDF files page by page.

**Why:** PyMuPDF is the fastest and most accurate Python PDF library. It handles complex PDFs with tables, multi-column layouts, and embedded fonts better than alternatives like `pdfplumber` or `PyPDF2`. It returns structured text with page numbers preserved.

### LangChain Text Splitters — RecursiveCharacterTextSplitter
**Used for:** Splitting parsed document text into overlapping chunks.

**Why:** Naive splitting at fixed character counts breaks sentences mid-word and loses context. `RecursiveCharacterTextSplitter` splits on paragraph → sentence → word boundaries in order, preserving as much semantic coherence as possible. `chunk_size=512` tokens with `chunk_overlap=64` tokens ensures each chunk fits in the embedding model's context window while overlapping chunks preserve cross-boundary context.

### spaCy — en_core_web_sm
**Used for:** Named Entity Recognition (NER) — extracting people, organizations, locations, and concepts from text.

**Why:** spaCy is the fastest production-grade NLP library in Python. The `en_core_web_sm` model extracts entities in milliseconds per chunk. These entities are stored in Neo4j to build the knowledge graph. Alternative: using the LLM for extraction — but that costs API tokens and is 100x slower.

---

## Machine Learning

### XGBoost
**Used for:** Predicting the estimated cost (in USD) of a query before running it.

**Why:** XGBoost is the gold standard for tabular regression problems. The cost model takes simple features (query word count, number of documents, model name, web search flag) and predicts API cost. XGBoost trains in seconds on synthetic data and runs inference in microseconds. A neural network would be massive overkill for this tabular task.

### scikit-learn
**Used for:** `train_test_split`, `StandardScaler`, and evaluation metrics during cost model training.

**Why:** scikit-learn is the standard Python ML utility library. It provides the preprocessing and evaluation tools used alongside XGBoost.

---

## Evaluation

### RAGAS 0.2.x
**Used for:** Automatically evaluating answer quality on three metrics: faithfulness, answer relevancy, and context precision.

**Why:** Human evaluation of RAG systems is expensive and slow. RAGAS provides reference-free LLM-based metrics:
- **Faithfulness**: Is the answer grounded in the retrieved context? (Detects hallucination)
- **Answer Relevancy**: Does the answer actually address the question?
- **Context Precision**: Are the retrieved chunks relevant to the query?

These scores are stored in PostgreSQL for trend analysis over time. If scores degrade, it signals retrieval or generation quality problems.

**Note:** RAGAS scores currently return 0.0 on Python 3.14 due to an internal `asyncio.timeout()` incompatibility. All other system functionality is unaffected.

---

## Frontend

### Next.js 14
**Used for:** The web UI — document upload, query interface, analytics dashboard, HITL review panel.

**Why:** Next.js is the leading React framework for production web applications. It supports both server-side rendering (for SEO and initial page load speed) and client-side interactivity. The App Router in Next.js 14 makes it easy to structure pages, layouts, and API route handlers.

### React 18
**Used for:** Component-based UI — reusable pieces like the query input box, source citation cards, and document list.

**Why:** React is the industry standard for building interactive UIs. The component model makes the code maintainable: the query component, document list, and analytics charts are all independent, reusable pieces.

### Tailwind CSS
**Used for:** Styling the UI — layout, colors, typography, responsiveness.

**Why:** Tailwind's utility-first classes mean styles are written directly in JSX without separate CSS files. This speeds up development and keeps styles co-located with the markup. No custom CSS is needed for standard UI patterns.

---

## Observability

### LangSmith
**Used for:** Tracing every LangGraph agent step — what was retrieved, what the LLM was given, what it returned, how long each node took.

**Why:** Without tracing, debugging agent pipelines is nearly impossible. LangSmith records every LLM call, tool use, and chain step. When a query returns a wrong answer, you can inspect exactly which documents were retrieved, what prompt was sent, and what the LLM generated. Free tier: 5000 traces/month.

**Config:** Set `LANGCHAIN_TRACING_V2=true` and `LANGSMITH_API_KEY` in `.env`.

### Python logging (structlog style)
**Used for:** Structured log output from every module.

**Why:** Every major operation (pipeline step, DB write, retrieval result) emits a timestamped log line with the module name and log level. This makes debugging fast — you can see exactly which step failed and why.

---

## DevOps & Configuration

### Docker Compose
**Used for:** Orchestrating all services (Qdrant, Neo4j, PostgreSQL, Redis, backend, frontend) in a single file.

**Why:** In a team or production environment, `docker compose up` starts the entire stack with one command. Each service runs in an isolated container with defined ports, environment variables, and health checks. On this development machine Docker Desktop was not available, so services run as local processes instead.

### GitHub Actions (`.github/workflows/ci.yml`)
**Used for:** Continuous integration — running tests automatically on every pull request.

**Why:** Automated tests catch regressions before they reach production. The CI pipeline runs: linting (ruff), type checking (mypy), unit tests (pytest), and integration tests against a test database. Pull requests cannot be merged if CI fails.

### python-dotenv / pydantic-settings
**Used for:** Loading the `.env` file into typed Python settings at startup.

**Why:** Hard-coding secrets (API keys, DB passwords) in source code is a security risk. The `.env` file keeps all secrets in one place, outside of version control (`.gitignore` excludes it). `pydantic-settings` validates every variable at startup — the app fails immediately with a clear error if a required key is missing.

---

## Summary Table

| Tool | Category | Why Chosen |
|---|---|---|
| Python 3.14 | Language | ML ecosystem, async support |
| FastAPI | Backend framework | Speed, auto-docs, async |
| LangGraph | Agent orchestration | Stateful multi-step pipelines |
| Groq (llama-3.3-70b) | LLM inference | Fastest inference, free tier |
| Qdrant | Vector DB | Native hybrid search (dense+sparse) |
| all-MiniLM-L6-v2 | Embeddings | Fast, local, no API cost |
| ms-marco cross-encoder | Reranker | Precision re-scoring after retrieval |
| Tavily | Web search | AI-native search results |
| Neo4j | Graph DB | Entity relationship traversal |
| PostgreSQL | Relational DB | Query logs, cost records, HITL |
| psycopg2 | PG driver | Python 3.14 async compatibility |
| SQLAlchemy | ORM | Type-safe DB interactions |
| Redis | Cache | Session cache, rate limiting |
| PyMuPDF | PDF parsing | Fastest, most accurate |
| RecursiveCharacterTextSplitter | Chunking | Semantic boundary awareness |
| spaCy | NER | Fast entity extraction |
| XGBoost | Cost prediction | Fast tabular ML |
| RAGAS | Evaluation | Automated answer quality scoring |
| Next.js 14 | Frontend | Production React framework |
| Tailwind CSS | Styling | Utility-first, fast development |
| LangSmith | Tracing | Agent step observability |
| Docker Compose | Orchestration | One-command stack startup |
| GitHub Actions | CI | Automated test on every PR |
