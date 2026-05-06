# OmniGraph AI — System Workflow Documentation

A detailed explanation of how OmniGraph AI works from the moment a user uploads a document
to the moment a verified, cited answer is returned. Written for future reference and onboarding.

---

## Table of Contents

1. [Big Picture — Two Main Workflows](#1-big-picture--two-main-workflows)
2. [Workflow A — Document Ingestion](#2-workflow-a--document-ingestion)
   - Stage 1: File Upload & Validation
   - Stage 2: File Parsing
   - Stage 3: Text Chunking
   - Stage 4: Metadata Tagging
   - Stage 5: Embedding & Vector Storage (Qdrant)
   - Stage 6: Knowledge Graph Storage (Neo4j)
   - Stage 7: Status Update
3. [Workflow B — Query Pipeline (8 Nodes)](#3-workflow-b--query-pipeline-8-nodes)
   - Node 1: Supervisor
   - Node 2: Researcher
   - Node 3: CRAG Grader
   - Node 4: Web Search (Conditional)
   - Node 5: Analyst
   - Node 6: Answer
   - Node 7: Verifier
   - Node 8: END
4. [Complete Data Flow Diagram](#4-complete-data-flow-diagram)
5. [The AgentState — What Travels Between Nodes](#5-the-agentstate--what-travels-between-nodes)
6. [Routing Logic — How Nodes Decide What Comes Next](#6-routing-logic--how-nodes-decide-what-comes-next)
7. [Database Layer — What Gets Written Where](#7-database-layer--what-gets-written-where)
8. [End-to-End Example](#8-end-to-end-example)

---

## 1. Big Picture — Two Main Workflows

OmniGraph AI has two independent workflows that connect to each other:

```
WORKFLOW A — INGESTION                    WORKFLOW B — QUERY
(Runs when a document is uploaded)        (Runs when a user asks a question)

User uploads PDF/Markdown                 User sends a question
        │                                         │
        ▼                                         ▼
  Parse the file                         8-Node LangGraph Pipeline
        │                                         │
        ▼                                         ▼
  Split into chunks                     Answer with citations returned
        │
        ▼
  Embed & store in Qdrant  ◄────── Workflow B searches these chunks
        │
        ▼
  Extract entities → Neo4j ◄────── Workflow B traverses these relationships
```

Workflow A prepares the knowledge base.
Workflow B queries the knowledge base and generates answers.
They share the same storage (Qdrant, Neo4j, PostgreSQL).

---

## 2. Workflow A — Document Ingestion

When a user uploads a file, the system processes it through **7 sequential stages**.
Stages 1–4 run synchronously before the HTTP response is returned.
Stages 5–7 run in a background task after the response is returned (so the user is not waiting).

```
HTTP POST /api/documents/upload
         │
         ▼
┌─────────────────────┐
│ Stage 1: Validate   │  Check file type (PDF or Markdown only)
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│ Stage 2: Parse      │  Extract text from the file
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│ Stage 3: Chunk      │  Split text into 512-token overlapping segments
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│ Stage 4: Tag        │  Add metadata (document ID, page number, section)
└──────────┬──────────┘
           │
           ├──── Write document record to PostgreSQL (status: "processing")
           ├──── Return HTTP 201 to user ("status: processing")
           │
           ▼  [Background task begins here]
┌─────────────────────┐
│ Stage 5: Embed      │  Convert each chunk to 384-dim vectors, store in Qdrant
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│ Stage 6: Graph      │  Extract entities with spaCy, store in Neo4j
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│ Stage 7: Update     │  Update PostgreSQL: status → "ready", chunk_count → N
└─────────────────────┘
```

---

### Stage 1 — File Upload & Validation

**File:** `backend/api/routes/documents.py`

**What happens:**
- The user sends a `multipart/form-data` POST request with the file attached
- FastAPI reads the file extension (`.pdf`, `.md`, `.markdown`)
- If the extension is not supported, an HTTP 415 error is returned immediately
- A UUID is generated as the document ID: `document_id = str(uuid.uuid4())`
- The file is saved to the `uploads/` folder with the UUID as the filename:
  `uploads/3f8a1b2c-xxxx-xxxx-xxxx-xxxxxxxxxxxx.pdf`
- A database record is created in PostgreSQL with `status = "processing"` and `chunk_count = 0`
- The HTTP 201 response is returned to the user immediately
- A background task is queued for Stages 5–7

**Why save to disk first:** The background ingestion task needs to read the file. Saving to disk means the HTTP handler can finish and close, while the background task reads from disk independently.

**What is stored at this stage:**
```
PostgreSQL → documents table:
  id          = "3f8a1b2c-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
  filename    = "3f8a1b2c-xxxx-xxxx-xxxx-xxxxxxxxxxxx.pdf"
  original_name = "research_paper.pdf"
  file_type   = "pdf"
  file_size   = 245890  (bytes)
  status      = "processing"
  chunk_count = 0
  created_at  = 2026-05-05T12:00:00
```

---

### Stage 2 — File Parsing

**File:** `backend/ingestion/parsers/pdf_parser.py` or `markdown_parser.py`

**What happens (PDF):**
- PyMuPDF (`fitz`) opens the PDF file
- Each page is extracted as a string, preserving paragraph breaks
- Page numbers are tracked for metadata
- The parser returns a structured dict:
  ```python
  {
      "title": "research_paper",
      "filename": "3f8a1b2c.pdf",
      "file_type": "pdf",
      "sections": [
          {"page": 1, "text": "Abstract: This paper presents..."},
          {"page": 2, "text": "Introduction: Retrieval-augmented..."},
          ...
      ]
  }
  ```

**What happens (Markdown):**
- The file is read as plain text
- Headers (`#`, `##`, `###`) are used to split the document into logical sections
- Each section becomes one entry in the `sections` list

**Why parse instead of using raw text:** Preserving page numbers and section boundaries allows the system to show users exactly where an answer came from ("Page 4, Section 2.1"). Raw text would lose this structure.

---

### Stage 3 — Text Chunking

**File:** `backend/ingestion/chunker.py`

**What happens:**
- LangChain's `RecursiveCharacterTextSplitter` is used with these settings:
  - `chunk_size = 512` tokens
  - `chunk_overlap = 64` tokens
- For each section from Stage 2, the chunker splits the text into segments
- The `RecursiveCharacterTextSplitter` tries to split at these boundaries in order:
  1. Paragraph breaks (`\n\n`)
  2. Sentence endings (`. `, `! `, `? `)
  3. Word boundaries (` `)
  4. Characters (last resort — avoids mid-word splits)
- Each chunk gets a unique `chunk_id` based on a hash of its content

**Example — input section (too long for one chunk):**
```
"Retrieval-Augmented Generation (RAG) is an AI framework that combines 
information retrieval with language generation. Standard RAG retrieves 
documents from a vector database... [500 more words]"
```

**Example — output chunks:**
```
Chunk 1: "Retrieval-Augmented Generation (RAG) is an AI framework that 
          combines information retrieval with language generation. Standard 
          RAG retrieves documents from a vector database..."  [512 tokens]

Chunk 2: "[last 64 tokens of chunk 1]... The key limitation is that standard 
          RAG has no way to evaluate whether the retrieved documents are 
          actually relevant to the query..."  [512 tokens, 64-token overlap]
```

**Why overlap:** The 64-token overlap ensures that if the answer spans a chunk boundary, both chunks contain enough context to be retrieved and understood. Without overlap, a sentence split across two chunks would produce two unusable fragments.

---

### Stage 4 — Metadata Tagging

**File:** `backend/ingestion/metadata_tagger.py`

**What happens:**
- Every chunk receives a metadata dictionary attached to its payload
- The metadata includes:
  - `document_id` — links back to the original document
  - `chunk_id` — unique identifier for this specific chunk
  - `page_number` — which page it came from (for PDFs)
  - `section_title` — which section it belongs to
  - `file_type` — `pdf` or `markdown`
  - `char_count` — length of the chunk text

**Why metadata matters:** When the system retrieves a chunk and uses it to answer a question, the metadata is what gets returned as the "source citation." The user sees "Source: Page 4 of research_paper.pdf" — that comes from the metadata stored here.

---

### Stage 5 — Embedding & Vector Storage

**File:** `backend/retrieval/vector_store.py`

**What happens — in detail:**

**Step 5a — Dense embedding:**
- The Sentence Transformer model `all-MiniLM-L6-v2` converts each chunk's text into a 384-dimensional floating-point vector
- This vector captures the *semantic meaning* of the text
- Two chunks about the same topic will have vectors that are close together in vector space, even if they use different words
- Example: "RAG improves accuracy" and "Retrieval augmentation reduces hallucination" would have similar vectors

**Step 5b — Sparse BM25 vector:**
- BM25 (Best Match 25) is a classic keyword frequency algorithm
- Each chunk is also converted into a *sparse* vector where:
  - Each dimension represents a specific word (identified by a hash of the word)
  - The value is the TF-IDF-like importance of that word in the chunk
  - Most dimensions are 0 (sparse) — only words present in the chunk have non-zero values
- Example: chunk about "CRAG" would have a high value at the dimension corresponding to "CRAG"

**Step 5c — Qdrant upsert:**
- Each chunk is stored as a Qdrant `PointStruct` containing:
  - `id` — integer derived from chunk_id hash
  - `vector` — dict with both `"dense"` (384 floats) and `"sparse"` (BM25 sparse vector)
  - `payload` — the full chunk dict (text + all metadata)
- The sync `QdrantClient.upsert()` is called via `asyncio.to_thread()` to avoid blocking the event loop

**Why both dense AND sparse:**
- Dense-only search is good at semantic similarity but misses exact keyword matches
- Sparse-only (BM25) is good at exact keywords but misses synonyms and paraphrasing
- Hybrid search uses both, then merges results with Reciprocal Rank Fusion — getting the benefits of both approaches with none of the individual weaknesses

---

### Stage 6 — Knowledge Graph Storage

**File:** `backend/retrieval/graph_store.py`  
**Requires:** Neo4j running on port 7687

**What happens:**
- spaCy NER (`en_core_web_sm`) scans each chunk and extracts named entities:
  - `PERSON` — people's names
  - `ORG` — organizations, companies
  - `GPE` — countries, cities
  - `PRODUCT` — product names
  - Custom: any capitalized noun phrase
- Neo4j stores a graph with three node types:
  ```
  (Document) -[:CONTAINS]-> (Chunk) -[:MENTIONS]-> (Entity)
  ```
- Example for a chunk mentioning "OpenAI" and "GPT-4":
  ```
  (Document: "ai_paper.pdf") 
      -[:CONTAINS]-> 
  (Chunk: "OpenAI released GPT-4 in March 2023...")
      -[:MENTIONS]-> 
  (Entity: "OpenAI")
      
  (Chunk: "OpenAI released GPT-4 in March 2023...")
      -[:MENTIONS]-> 
  (Entity: "GPT-4")
  ```
- This graph enables multi-hop queries: "Find all chunks that mention both 'OpenAI' and 'safety'"

**If Neo4j is offline:** This stage is skipped with a warning log. All other stages complete normally. The system falls back to vector-only retrieval during queries.

---

### Stage 7 — Status Update

**File:** `backend/api/routes/documents.py` → `_run_ingestion()`

**What happens:**
- After Stages 5 and 6 complete, the PostgreSQL record is updated:
  - `status` → `"ready"` (or `"failed"` if an error occurred)
  - `chunk_count` → the number of chunks stored in Qdrant

**What the user sees:**
- They can poll `GET /api/documents/{document_id}` and watch `status` change from `"processing"` to `"ready"`
- Once `"ready"`, the document is immediately available for queries

---

## 3. Workflow B — Query Pipeline (8 Nodes)

When a user asks a question, it goes through a **LangGraph state machine** with **8 nodes**.
LangGraph is a directed graph framework — each node is a Python function that reads from and writes to a shared `AgentState` dictionary. The graph decides which node runs next based on the current state.

```
                        ┌─────────────────────────────────────────────────┐
                        │              LANGGRAPH PIPELINE                  │
                        │                                                   │
  User Query            │  ┌──────────┐                                    │
──────────────────────► │  │  START   │                                    │
                        │  └────┬─────┘                                    │
                        │       │                                           │
                        │       ▼                                           │
                        │  ┌──────────────┐                                │
                        │  │ NODE 1       │  Decides which path to take    │
                        │  │ Supervisor   │  based on query type           │
                        │  └──────┬───────┘                                │
                        │         │                                         │
                        │    ┌────┴────────────────────┐                   │
                        │    │                         │                   │
                        │    ▼                         ▼                   │
                        │  [document_research]    [direct_answer]          │
                        │    │                         │                   │
                        │    ▼                         │                   │
                        │  ┌──────────────┐            │                   │
                        │  │ NODE 2       │            │                   │
                        │  │ Researcher   │  Retrieves from Qdrant+Neo4j   │
                        │  └──────┬───────┘            │                   │
                        │         │                     │                   │
                        │         ▼                     │                   │
                        │  ┌──────────────┐             │                   │
                        │  │ NODE 3       │             │                   │
                        │  │ CRAG Grader  │  Scores each doc 0.0–1.0       │
                        │  └──────┬───────┘             │                   │
                        │         │                      │                   │
                        │    ┌────┴──────────────┐       │                   │
                        │    │                   │       │                   │
                        │    ▼                   ▼       │                   │
                        │  [avg < 0.5]      [avg ≥ 0.5]  │                   │
                        │  [web search]          │        │                   │
                        │    │                   │        │                   │
                        │    ▼                   │        │                   │
                        │  ┌──────────────┐      │        │                   │
                        │  │ NODE 4       │      │        │                   │
                        │  │ Web Search   │      │        │                   │
                        │  └──────┬───────┘      │        │                   │
                        │         │              │        │                   │
                        │         └──────┬───────┘        │                   │
                        │                │                 │                   │
                        │                ▼                 │                   │
                        │  ┌──────────────┐               │                   │
                        │  │ NODE 5       │               │                   │
                        │  │ Analyst      │  Graph multi-hop enrichment       │
                        │  └──────┬───────┘               │                   │
                        │         │                        │                   │
                        │         └───────────────┬────────┘                   │
                        │                         │                            │
                        │                         ▼                            │
                        │  ┌──────────────┐                                   │
                        │  │ NODE 6       │                                   │
                        │  │ Answer       │  Generates answer with citations  │
                        │  └──────┬───────┘                                   │
                        │         │                                            │
                        │         ▼                                            │
                        │  ┌──────────────┐                                   │
                        │  │ NODE 7       │                                   │
                        │  │ Verifier     │  Checks: is the answer grounded?  │
                        │  └──────┬───────┘                                   │
                        │         │                                            │
                        │         ▼                                            │
                        │  ┌──────────────┐                                   │
                        │  │ NODE 8 / END │  Return answer to user            │
                        │  └──────────────┘                                   │
                        │                                                      │
                        └──────────────────────────────────────────────────────┘
```

---

### Node 1 — Supervisor

**File:** `backend/agents/supervisor.py`  
**Purpose:** Route the query to the correct processing path  
**LLM call:** Yes — 1 call to `llama-3.3-70b-versatile`

**Input from AgentState:**
- `query` — the user's question text

**What happens:**
- The supervisor sends the user's query to the Groq LLM with a routing prompt
- The prompt describes three possible routes and asks the LLM to pick one:
  - `"document_research"` — the query is asking for information from documents (facts, summaries, explanations)
  - `"data_analysis"` — the query is asking about relationships, patterns, or structured data
  - `"direct_answer"` — the query is conversational and does not require document retrieval
- The LLM returns a JSON object: `{"route": "document_research"}`
- The supervisor parses the JSON
- If parsing fails (LLM returns unexpected format), a regex fallback extracts the route value
- If all else fails, it defaults to `"document_research"` (the safest option for an enterprise knowledge system)

**Output written to AgentState:**
- `route` — `"document_research"` | `"data_analysis"` | `"direct_answer"`

**Routing decision:**
- `document_research` → go to Node 2 (Researcher)
- `data_analysis` → go to Node 2 (Researcher, same path)
- `direct_answer` → skip to Node 6 (Answer) directly

**Example:**
```
Query: "What are the SLA thresholds in our vendor contract?"
Supervisor decides: "document_research"
→ Pipeline proceeds to Node 2

Query: "What is 2 + 2?"
Supervisor decides: "direct_answer"
→ Pipeline skips to Node 6
```

---

### Node 2 — Researcher

**File:** `backend/agents/workers/researcher.py`  
**File:** `backend/retrieval/hybrid_retriever.py`  
**Purpose:** Retrieve the most relevant document chunks from all available sources  
**LLM call:** No — purely retrieval

**Input from AgentState:**
- `query` — the user's question
- `document_ids` — optional list of specific document IDs to restrict search to

**What happens — 3 retrieval methods run in combination:**

**Method A — Dense vector search:**
- The query text is embedded using `all-MiniLM-L6-v2` (same model used during ingestion)
- The resulting 384-dim vector is compared against all stored chunk vectors using cosine similarity
- Returns the top-K chunks most semantically similar to the query

**Method B — BM25 sparse search:**
- The query is converted to a BM25 sparse vector
- This is compared against all stored BM25 sparse vectors
- Returns the top-K chunks with the most relevant keyword matches

**Method C — Graph traversal (Neo4j):**
- The researcher extracts key terms from the query (capitalized words or first 3 words)
- For each key term, a Cypher query runs against Neo4j:
  ```cypher
  MATCH (e:Entity)
  WHERE toLower(e.text) CONTAINS toLower($entity)
  MATCH (e)<-[:MENTIONS]-(c:Chunk)
  RETURN c.id, c.text, c.document_id
  LIMIT 10
  ```
- This finds chunks that explicitly mention the key entities from the query

**Merging — Reciprocal Rank Fusion (RRF):**
- Results from all three methods are combined using RRF
- Each chunk gets a score based on its position in each individual ranking:
  ```
  score(chunk) = Σ  1 / (rank_in_list + 60)
  ```
- A chunk that appears at rank 1 in dense search AND rank 3 in BM25 gets a higher combined score than a chunk that only appears in one list
- The 60 is a smoothing constant (standard in RRF)

**Re-ranking:**
- After RRF, the top results are re-ranked using the cross-encoder `ms-marco-MiniLM-L-6-v2`
- The cross-encoder reads BOTH the query and each chunk together and scores them as a pair
- This is more accurate than embedding similarity because the cross-encoder has full context
- The re-ranked top-10 chunks are the final output

**Output written to AgentState:**
- `retrieved_docs` — list of up to 10 chunk dicts, each containing:
  - `text` — the chunk content
  - `chunk_id` — unique chunk identifier
  - `document_id` — which document it came from
  - `score` — relevance score
  - `page_number` — page in the original document
  - `source` — `"qdrant"` or `"graph"`

---

### Node 3 — CRAG Grader

**File:** `backend/agents/crag.py`  
**Purpose:** Evaluate whether the retrieved documents are actually relevant, and decide whether to use them or fall back to web search  
**LLM call:** Yes — 1 call per retrieved document (up to 10 calls)

**Input from AgentState:**
- `query` — the user's question
- `retrieved_docs` — the chunks from Node 2

**What happens:**

**Step 3a — Relevance scoring:**
- For each retrieved chunk, the LLM is asked:
  > "On a scale of 0.0 to 1.0, how relevant is this document chunk to answering the question? Return ONLY a float."
- The LLM returns a score for each chunk
- Chunks are sorted by their relevance scores

**Step 3b — Average score calculation:**
- The average of all individual chunk scores is calculated
- Example: 10 chunks with scores [0.9, 0.8, 0.7, 0.6, 0.5, 0.3, 0.2, 0.1, 0.1, 0.0]
  - Average = 0.42
  - Decision: **below threshold (0.5) → trigger web search**

**Step 3c — Routing decision:**
- `average_score >= 0.5` → documents are sufficiently relevant → skip Node 4, go to Node 5
- `average_score < 0.5` → documents are not relevant enough → go to Node 4 (Web Search)
- If `retrieved_docs` is empty → automatically go to Node 4 (nothing to grade)

**Output written to AgentState:**
- `relevance_scores` — list of float scores for each retrieved doc
- `needs_web_search` — boolean (`True` if average < 0.5)

**Why this matters:** This is the core of Corrective RAG. Without this node, the pipeline would always use whatever documents were retrieved — even completely irrelevant ones. The LLM would then generate a hallucinated answer based on wrong context. The grader acts as a quality gate.

**Example:**
```
Query: "What is the penalty clause in the vendor SLA?"
Retrieved docs: [chunks from a general IT policy document, not the vendor contract]
Scores: [0.2, 0.1, 0.3, 0.1, 0.2]
Average: 0.18
Decision: needs_web_search = True → go to Node 4
```

---

### Node 4 — Web Search (Conditional)

**File:** `backend/agents/crag.py` → `web_search_node()`  
**Purpose:** Fetch fresh, relevant information from the live web when local documents are insufficient  
**LLM call:** No — purely a Tavily API call  
**Runs only when:** `needs_web_search = True` from Node 3

**Input from AgentState:**
- `query` — the original user question

**What happens:**
- The Tavily Search API is called with the query
- Tavily returns structured results (not raw HTML):
  ```python
  [
      {
          "title": "SLA Best Practices — Vendor Management",
          "url": "https://example.com/sla-guide",
          "content": "Standard SLA penalty clauses include...",
          "score": 0.95
      },
      ...
  ]
  ```
- Each Tavily result is converted into the same chunk format used by Qdrant results:
  ```python
  {
      "chunk_id": "https://example.com/sla-guide",
      "document_id": "web",
      "text": "Standard SLA penalty clauses include...",
      "score": 0.95,
      "url": "https://example.com/sla-guide",
      "title": "SLA Best Practices — Vendor Management",
      "source": "web"
  }
  ```
- These web results **replace** the low-quality local results in `retrieved_docs`

**Output written to AgentState:**
- `retrieved_docs` — overwritten with Tavily results
- `web_results` — the raw Tavily response (stored for analytics)

**Why Tavily:** Tavily is a search API designed for AI agents. Unlike Google Search API, Tavily returns the actual text content of each result (not just a snippet), making it immediately usable as context for the LLM without additional scraping.

---

### Node 5 — Analyst

**File:** `backend/agents/workers/analyst.py`  
**Purpose:** Enrich the retrieved context with structured graph knowledge from Neo4j  
**LLM call:** No — purely graph database traversal

**Input from AgentState:**
- `query` — the user's question
- `retrieved_docs` — the current list of retrieved chunks (from Node 2 or Node 4)

**What happens:**
- The query is parsed to extract key entities (capitalized words, technical terms)
- For each entity, a multi-hop graph query runs against Neo4j:
  ```cypher
  MATCH (e:Entity)
  WHERE toLower(e.text) CONTAINS toLower($entity)
  MATCH (e)<-[:MENTIONS]-(c:Chunk)
  OPTIONAL MATCH (c)-[:MENTIONS]->(e2:Entity)<-[:MENTIONS]-(c2:Chunk)
  RETURN DISTINCT c.id, c.text, c.document_id,
                  collect(DISTINCT e.text)[..5] AS entities
  LIMIT 10
  ```
- This finds not just direct mentions, but also second-degree connections:
  - Direct: chunks that mention "OpenAI"
  - Multi-hop: chunks that mention entities co-mentioned with "OpenAI" (like "GPT-4", "Sam Altman")
- New unique chunks from Neo4j are appended to `retrieved_docs`
- Duplicate chunks (already in the list) are filtered out by `chunk_id`
- **If Neo4j is offline:** this node logs a warning and passes through unchanged

**Output written to AgentState:**
- `retrieved_docs` — original chunks plus any additional graph-retrieved chunks (deduplicated)

**Why this adds value:** Vector search finds semantically similar chunks. Graph traversal finds *connected* chunks — pieces of information that are related through shared entities even if they don't use similar language. For complex analytical questions ("How do our three main vendors compare on uptime?"), graph traversal can pull together information from three separate vendor contracts through their shared entity "SLA uptime."

---

### Node 6 — Answer

**File:** `backend/agents/workers/answer.py`  
**Purpose:** Generate the final natural-language answer with inline source citations  
**LLM call:** Yes — 1 call (the main generation call)

**Input from AgentState:**
- `query` — the user's question
- `retrieved_docs` — the full, enriched, re-ranked list of context chunks

**What happens:**

**Step 6a — Context assembly:**
- All chunks in `retrieved_docs` are numbered [1], [2], [3], etc.
- Each chunk's text is placed into the prompt with its index number
- The prompt instructs the LLM to cite sources inline using these numbers

**Step 6b — Answer generation:**
- The LLM is given the query + numbered context and generates an answer
- The prompt explicitly requires:
  - Every factual claim must reference a source number inline: `[1]`, `[2]`, etc.
  - If the context does not contain enough information, say so instead of guessing
  - Keep the answer concise but complete
- Example prompt structure:
  ```
  Context:
  [1] "SLA thresholds are defined as 99.9% uptime..."
  [2] "Penalty clauses apply when monthly uptime falls below..."
  ...

  Question: What are the SLA thresholds in the vendor contract?

  Answer (cite sources inline):
  ```

**Step 6c — Citation extraction:**
- The answer text is scanned for citation markers `[1]`, `[2]`, etc.
- These are matched back to the source chunks
- The `citations` list is built from the chunk_ids of cited sources
- The `sources` list is built from the full chunk metadata of cited sources

**Step 6d — Token counting:**
- The total tokens used in this call are recorded in `tokens_used`
- This feeds into the cost calculation

**Output written to AgentState:**
- `agent_response` — the full answer text with inline citations
- `citations` — list of cited chunk IDs
- `sources` — list of full source objects (text, URL, title, score) for the front-end to display
- `tokens_used` — total token count

---

### Node 7 — Verifier

**File:** `backend/agents/workers/verifier.py`  
**Purpose:** Check whether the generated answer is actually grounded in the cited sources, and flag it for human review if confidence is low  
**LLM call:** Yes — 1 call

**Input from AgentState:**
- `query` — the original question
- `agent_response` — the generated answer from Node 6
- `sources` — the source chunks that were cited

**What happens:**

**Step 7a — Grounding check:**
- The LLM is given the answer, the question, and all cited sources
- It is asked three things:
  1. Is every factual claim in the answer actually supported by the provided sources?
  2. Are there any claims that appear to be invented (not from any source)?
  3. Assign a confidence score from 0.0 to 1.0

**Step 7b — HITL decision:**
- `confidence >= 0.7` AND `grounded = True` → `hitl_required = False` — answer is reliable
- `confidence < 0.7` OR `grounded = False` → `hitl_required = True` — escalate for human review

**Step 7c — Human review queue:**
- If `hitl_required = True`, a record is created in the PostgreSQL `human_reviews` table:
  ```
  query_log_id     = "d2177003-xxxx"
  status           = "pending"
  original_answer  = "The SLA threshold is 99.9% uptime [1]..."
  reviewed_at      = null (waiting for human)
  ```
- The HITL dashboard (`GET /api/review/pending`) shows all pending reviews
- A human reviewer can approve, correct, or reject the answer

**Output written to AgentState:**
- `verification_passed` — `True` if grounded and confident, `False` otherwise
- `verification_reason` — the LLM's explanation (e.g., "Claim about penalty amount not supported by sources")
- `hitl_required` — boolean, `True` if human review is needed

---

### Node 8 — END

**What happens:**
- LangGraph's special `END` node terminates the pipeline
- The final `AgentState` is returned from `run_pipeline()`
- The FastAPI route handler receives the result dict
- Three things happen in sequence:
  1. The query log, cost record, and (if needed) HITL review are written to PostgreSQL
  2. RAGAS evaluation runs asynchronously to score the answer quality
  3. The HTTP response is built and returned to the user

**The HTTP response JSON includes:**
```json
{
  "query_id": "d2177003-xxxx-xxxx",
  "answer": "The SLA threshold is 99.9% uptime [1]...",
  "citations": ["chunk-id-1", "chunk-id-2"],
  "sources": [
    {
      "index": 1,
      "chunk_id": "chunk-id-1",
      "document_id": "3f8a1b2c-xxxx",
      "text": "SLA thresholds are defined as 99.9% uptime...",
      "score": 0.94,
      "title": "Vendor Contract 2025"
    }
  ],
  "cost_estimate": 0.00012,
  "tokens_used": 1247,
  "verification_status": true,
  "verification_reason": "All claims supported by cited sources.",
  "hitl_required": false,
  "response_time_ms": 8420,
  "ragas_scores": {
    "faithfulness": 0.92,
    "answer_relevancy": 0.88,
    "context_precision": 0.85
  }
}
```

---

## 4. Complete Data Flow Diagram

```
USER UPLOADS A DOCUMENT
═══════════════════════

  Browser  ──POST /api/documents/upload──►  FastAPI Route
                                                │
                                     Save file to disk
                                                │
                                     Create DB record (status: processing)
                                                │
                                     Return HTTP 201  ──────────────► Browser sees "processing"
                                                │
                                     [Background Task]
                                                │
                                         Parse file (PyMuPDF / Markdown parser)
                                                │
                                         Split into chunks (RecursiveCharacterTextSplitter)
                                                │
                                         Tag metadata (doc ID, page, section)
                                                │
                                         Embed chunks (all-MiniLM-L6-v2)  →  384-dim vectors
                                                │
                                         Build BM25 sparse vectors
                                                │
                                         Upsert to Qdrant  ─────────────────►  Qdrant DB
                                                │
                                         Extract entities (spaCy NER)
                                                │
                                         Store graph (document→chunk→entity) ──► Neo4j DB
                                                │
                                     Update DB record (status: ready, chunk_count: N)
                                                │
                                     Browser polls GET /api/documents/{id}
                                                │
                                     Browser sees "ready — N chunks"



USER ASKS A QUESTION
════════════════════

  Browser ──POST /api/query──► FastAPI Route
                                     │
                           XGBoost predicts cost
                                     │
                           ┌─────────▼─────────────────────────────────────────────┐
                           │              LangGraph Pipeline (AgentState)           │
                           │                                                        │
                           │  [Node 1 — Supervisor]                                 │
                           │  LLM decides route: document_research                 │
                           │                                                        │
                           │  [Node 2 — Researcher]                                 │
                           │  Query → embedding → Qdrant dense search              │
                           │  Query → BM25 vector → Qdrant sparse search           │
                           │  Query entities → Neo4j multi-hop traversal           │
                           │  Merge results with RRF → top-10 chunks               │
                           │  Re-rank with cross-encoder ms-marco-MiniLM           │
                           │                                                        │
                           │  [Node 3 — CRAG Grader]                                │
                           │  LLM scores each chunk: 0.0–1.0                       │
                           │  Average = 0.65 → above 0.5 threshold                 │
                           │  → use local docs (skip web search)                   │
                           │                                                        │
                           │  [Node 5 — Analyst]                                    │
                           │  Neo4j multi-hop adds 2 more related chunks           │
                           │                                                        │
                           │  [Node 6 — Answer]                                     │
                           │  LLM generates answer with [1], [2] inline citations  │
                           │                                                        │
                           │  [Node 7 — Verifier]                                   │
                           │  LLM checks: answer grounded? confidence = 0.91       │
                           │  hitl_required = False                                 │
                           │                                                        │
                           └──────────────────────────────────────────────┬─────────┘
                                                                           │
                                                    Write to PostgreSQL:
                                                    - query_logs table
                                                    - cost_records table
                                                           │
                                                    Run RAGAS evaluation
                                                    (faithfulness, relevancy, precision)
                                                    Write scores to evaluations table
                                                           │
                                                    Return HTTP 200 JSON
                                                           │
  Browser ◄──────────── Answer + sources + citations + cost + verification ─────────┘
```

---

## 5. The AgentState — What Travels Between Nodes

Every node reads from and writes to a single shared `AgentState` TypedDict object. This is the "memory" of the pipeline — it accumulates data as it passes through each node.

```python
class AgentState(TypedDict):
    # INPUT — set by the API before the pipeline starts
    query:              str              # The user's question
    document_ids:       list[str] | None # Restrict search to specific docs (optional)

    # SET BY NODE 2 — Researcher
    retrieved_docs:     list[dict]       # List of retrieved chunks with text + metadata

    # SET BY NODE 3 — CRAG Grader
    relevance_scores:   list[float]      # Score per retrieved chunk (0.0–1.0)
    needs_web_search:   bool             # True if average score < 0.5

    # SET BY NODE 4 — Web Search (only if needs_web_search = True)
    web_results:        list[dict]       # Raw Tavily search results

    # SET BY NODE 6 — Answer
    agent_response:     str              # The full answer text with [N] citations
    citations:          list[str]        # chunk_ids of all cited sources
    sources:            list[dict]       # Full source objects for the front-end

    # SET BY NODE 7 — Verifier
    verification_passed: bool            # True if answer is grounded and confident
    verification_reason: str             # LLM's explanation of the verification result
    hitl_required:      bool             # True if human review is needed

    # ACCUMULATED ACROSS NODES — used for billing and analytics
    cost_estimate:      float            # Estimated USD cost of all LLM calls
    tokens_used:        int              # Total tokens consumed across all LLM calls
    iteration_count:    int              # How many pipeline iterations ran (Annotated[int, operator.add])

    # ROUTING — used by LangGraph to decide edge paths
    route:              str              # "document_research" | "data_analysis" | "direct_answer"

    # ERROR HANDLING
    error:              str | None       # Error message if any node fails
```

**Key design principle:** Each node only reads what it needs and only writes new fields. Nodes never overwrite fields they did not create (except Node 4 which replaces `retrieved_docs` with web results when the local retrieval is insufficient).

---

## 6. Routing Logic — How Nodes Decide What Comes Next

LangGraph defines **conditional edges** — functions that look at the current `AgentState` and return the name of the next node to run.

```
After Node 1 (Supervisor):
  state["route"] == "direct_answer"    → go to Node 6 (Answer)
  state["route"] == "document_research" → go to Node 2 (Researcher)
  state["route"] == "data_analysis"    → go to Node 2 (Researcher)
  default                               → go to Node 2 (Researcher)

After Node 3 (CRAG Grader):
  state["needs_web_search"] == True    → go to Node 4 (Web Search)
  state["needs_web_search"] == False   → go to Node 5 (Analyst)
  len(state["retrieved_docs"]) == 0    → go to Node 4 (Web Search)

After Node 4 (Web Search):
  always                               → go to Node 5 (Analyst)

After Node 5 (Analyst):
  always                               → go to Node 6 (Answer)

After Node 6 (Answer):
  always                               → go to Node 7 (Verifier)

After Node 7 (Verifier):
  always                               → END
```

This routing logic is defined in `backend/agents/graph.py` using:
```python
graph.add_conditional_edges("supervisor", supervisor_router, {...})
graph.add_conditional_edges("crag_grader", crag_router, {...})
```

---

## 7. Database Layer — What Gets Written Where

| Data | Database | Table | Written by | When |
|---|---|---|---|---|
| Document record (processing) | PostgreSQL | `documents` | Upload route | On upload |
| Document record (ready) | PostgreSQL | `documents` | Background task | After ingestion |
| Chunk vectors (dense + sparse) | Qdrant | `omnigraph_docs` | Background task | After ingestion |
| Entity graph | Neo4j | Nodes + relationships | Background task | After ingestion |
| Query log | PostgreSQL | `query_logs` | Query route | After pipeline |
| Cost record (per day) | PostgreSQL | `cost_records` | Query route | After pipeline |
| HITL review record | PostgreSQL | `human_reviews` | Query route | If hitl_required |
| RAGAS evaluation scores | PostgreSQL | `evaluations` | RAGAS evaluator | After pipeline |

**PostgreSQL schema summary:**

```
documents
  id, filename, original_name, file_type, file_size,
  chunk_count, status, metadata_, created_at

query_logs
  id, query, answer, citations (JSON), sources (JSON),
  cost_estimate, actual_cost, tokens_used, verification_passed,
  hitl_required, needs_web_search, iteration_count,
  response_time_ms, model_name, created_at

evaluations
  id, query_log_id (FK), faithfulness, answer_relevancy,
  context_precision, raw_scores (JSON), created_at

human_reviews
  id, query_log_id (FK), status (pending/approved/corrected/rejected),
  original_answer, corrected_answer, reviewer_notes, reviewed_at

cost_records
  id, date (unique per day), predicted_cost, actual_cost,
  query_count, tokens_used
```

---

## 8. End-to-End Example

**Scenario:** A user uploads a PDF vendor contract and then asks about SLA penalty clauses.

---

**Step 1: Upload**
```
POST /api/documents/upload
File: vendor_contract_2025.pdf (2.4MB, 48 pages)

← Response (immediate):
{
  "document_id": "3f8a1b2c-xxxx",
  "status": "processing"
}
```

**Steps 2–7 (background, ~15 seconds):**
- PyMuPDF extracts 48 pages of text
- RecursiveCharacterTextSplitter creates 312 chunks (512 tokens each, 64 overlap)
- all-MiniLM-L6-v2 encodes 312 × 384-dim vectors
- BM25 sparse vectors built for all 312 chunks
- 312 Qdrant points upserted (dense + sparse)
- spaCy finds 847 entity mentions across all chunks
- Neo4j stores: 1 Document node → 312 Chunk nodes → 184 Entity nodes
- PostgreSQL updated: status="ready", chunk_count=312

```
GET /api/documents/3f8a1b2c-xxxx

← Response:
{
  "status": "ready",
  "chunk_count": 312
}
```

---

**Step 2: Query**
```
POST /api/query
{
  "query": "What are the SLA penalty clauses if uptime drops below threshold?",
  "document_ids": ["3f8a1b2c-xxxx"]
}
```

**Node 1 — Supervisor:**
- LLM receives: "What are the SLA penalty clauses if uptime drops below threshold?"
- LLM returns: `{"route": "document_research"}`
- AgentState.route = "document_research"

**Node 2 — Researcher:**
- Query embedded → 384-dim vector
- Qdrant dense search on `3f8a1b2c-xxxx` collection → 10 chunks (pages 12–18 of contract)
- Qdrant BM25 search → 10 chunks (high "penalty", "uptime", "SLA" keyword hits)
- RRF merges: 14 unique chunks, re-ranked
- Cross-encoder re-ranks: final top-10 chunks, highest scoring are pages 14–16
- Neo4j traversal finds "SLA" entity → 2 additional chunks from page 22 (dispute resolution)
- AgentState.retrieved_docs = 12 chunks

**Node 3 — CRAG Grader:**
- Chunk from page 14: score = 0.96 ("penalty clause if uptime < 99.5%...")
- Chunk from page 15: score = 0.91 ("monthly credit calculation formula...")
- Chunk from page 16: score = 0.88 ("downtime definition for SLA purposes...")
- Other chunks: scores 0.5–0.8
- Average score = 0.73
- Decision: 0.73 ≥ 0.5 → needs_web_search = False → skip to Node 5

**Node 5 — Analyst:**
- Graph traversal for "SLA", "penalty", "uptime"
- Finds 1 additional chunk from page 31 (governing law, relevant to disputes)
- AgentState.retrieved_docs = 13 chunks

**Node 6 — Answer:**
- LLM receives query + 13 numbered context chunks
- Generates:
  > "If monthly uptime falls below 99.5%, the vendor owes a service credit equal to 10% of the monthly fee [1]. Credits increase to 25% if uptime falls below 99.0% [1]. The credit must be claimed within 30 days of the SLA breach [2]. Repeated breaches (3 or more in a 12-month period) constitute grounds for contract termination without penalty [3]."
- Citations extracted: [1] = page 14 chunk, [2] = page 15 chunk, [3] = page 16 chunk

**Node 7 — Verifier:**
- LLM reads the answer alongside sources [1], [2], [3]
- Confirms: every claim maps to cited source text
- Confidence = 0.95, grounded = True
- hitl_required = False

**Final response (POST /api/query ←):**
```json
{
  "query_id": "d2177003-xxxx",
  "answer": "If monthly uptime falls below 99.5%, the vendor owes a service credit equal to 10% of the monthly fee [1]...",
  "citations": ["chunk-page-14-xxxx", "chunk-page-15-xxxx", "chunk-page-16-xxxx"],
  "sources": [
    {
      "index": 1,
      "document_id": "3f8a1b2c-xxxx",
      "text": "If monthly uptime falls below 99.5%, Vendor shall credit...",
      "title": "vendor_contract_2025.pdf",
      "score": 0.96
    },
    ...
  ],
  "cost_estimate": 0.00014,
  "tokens_used": 1580,
  "verification_status": true,
  "verification_reason": "All claims are directly supported by cited contract clauses.",
  "hitl_required": false,
  "response_time_ms": 9240,
  "ragas_scores": {
    "faithfulness": 0.94,
    "answer_relevancy": 0.91,
    "context_precision": 0.89
  }
}
```

**Total time: ~9.2 seconds**
- Node 1 Supervisor: ~0.5s (1 LLM call)
- Node 2 Researcher: ~0.8s (embedding + Qdrant + cross-encoder)
- Node 3 CRAG Grader: ~4.2s (12 LLM calls, one per chunk)
- Node 5 Analyst: ~0.3s (Neo4j query)
- Node 6 Answer: ~1.8s (1 LLM call, answer generation)
- Node 7 Verifier: ~1.6s (1 LLM call)
- DB writes + RAGAS: ~0.3s (async, overlapped)

---

*This document covers the complete internal mechanics of OmniGraph AI as of version 1.0.0.*  
*For startup instructions see `HOW_TO_RUN.md`. For tool choices see `TECH_STACK.md`. For project goals see `PROJECT_OVERVIEW.md`.*
