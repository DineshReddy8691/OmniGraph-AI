"""Seed script — downloads 3 public PDFs, ingests them, and runs 5 sample queries."""
import asyncio
import os
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

PUBLIC_PDFS = [
    {
        "url": "https://arxiv.org/pdf/1706.03762",
        "filename": "attention_is_all_you_need.pdf",
        "description": "Attention Is All You Need (Transformer paper)",
    },
    {
        "url": "https://arxiv.org/pdf/2005.11401",
        "filename": "rag_paper.pdf",
        "description": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
    },
    {
        "url": "https://arxiv.org/pdf/2312.10997",
        "filename": "corrective_rag.pdf",
        "description": "Corrective Retrieval Augmented Generation",
    },
]

SAMPLE_QUERIES = [
    "What is the attention mechanism and how does it work in transformers?",
    "How does retrieval-augmented generation improve language model accuracy?",
    "What is corrective RAG and when does it trigger web search?",
    "Compare the architecture of the original Transformer with RAG systems.",
    "What are the main evaluation metrics used in RAG systems?",
]


def download_pdfs() -> list[Path]:
    paths = []
    for pdf_info in PUBLIC_PDFS:
        dest = UPLOAD_DIR / pdf_info["filename"]
        if dest.exists():
            print(f"Already downloaded: {pdf_info['filename']}")
            paths.append(dest)
            continue
        print(f"Downloading {pdf_info['description']}...")
        try:
            urllib.request.urlretrieve(pdf_info["url"], dest)
            print(f"  Saved to {dest}")
            paths.append(dest)
        except Exception as e:
            print(f"  Failed to download {pdf_info['url']}: {e}")
    return paths


async def ingest_pdfs(paths: list[Path]) -> list[str]:
    import uuid
    from backend.ingestion.pipeline import ingest_document
    from backend.retrieval.vector_store import ensure_collection
    from backend.retrieval.graph_store import ensure_constraints, create_document_node

    await ensure_collection()
    await ensure_constraints()

    doc_ids = []
    for path in paths:
        doc_id = str(uuid.uuid4())
        print(f"Ingesting {path.name} (id={doc_id})...")
        try:
            count = await ingest_document(path, doc_id, "pdf")
            print(f"  Stored {count} chunks")
            doc_ids.append(doc_id)
        except Exception as e:
            print(f"  Failed: {e}")

    return doc_ids


async def run_sample_queries(doc_ids: list[str]) -> None:
    from backend.agents.graph import run_pipeline

    print("\n--- Running sample queries ---\n")
    for query in SAMPLE_QUERIES:
        print(f"Q: {query}")
        try:
            result = await run_pipeline(query=query, document_ids=doc_ids if doc_ids else None)
            answer = result.get("agent_response", "")[:200]
            print(f"A: {answer}...")
            print(f"   Verified: {result.get('verification_passed')} | Cost: ${result.get('cost_estimate', 0):.6f}")
        except Exception as e:
            print(f"   Error: {e}")
        print()


async def main() -> None:
    print("=== OmniGraph AI Seed Script ===\n")
    paths = download_pdfs()

    if not paths:
        print("No PDFs available — skipping ingestion")
        return

    doc_ids = await ingest_pdfs(paths)
    await run_sample_queries(doc_ids)
    print("Seed complete!")


if __name__ == "__main__":
    asyncio.run(main())
