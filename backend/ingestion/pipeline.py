from pathlib import Path
from typing import Any
from backend.ingestion.parsers.pdf_parser import parse_pdf
from backend.ingestion.parsers.markdown_parser import parse_markdown
from backend.ingestion.chunker import chunk_document
from backend.ingestion.metadata_tagger import tag_chunks
from backend.retrieval.vector_store import upsert_chunks
from backend.retrieval.graph_store import (
    create_document_node,
    create_chunk_nodes,
    extract_and_store_entities,
)
from backend.utils.logger import get_logger

logger = get_logger(__name__)


async def ingest_document(
    file_path: str | Path,
    document_id: str,
    file_type: str,
) -> int:
    """Full ingestion pipeline: parse → chunk → embed → store in Qdrant + Neo4j."""
    file_path = Path(file_path)
    logger.info("Starting ingestion for %s (id=%s)", file_path.name, document_id)

    # 1. Parse
    if file_type == "pdf":
        parsed = parse_pdf(file_path)
    elif file_type in ("markdown", "md"):
        parsed = parse_markdown(file_path)
    else:
        raise ValueError(f"Unsupported file type: {file_type}")

    # 2. Chunk
    chunks = chunk_document(parsed, document_id, use_semantic_merge=True)

    # 3. Tag metadata
    chunks = tag_chunks(chunks, document_id)

    # 4. Upsert into Qdrant
    count = await upsert_chunks(chunks)

    # 5. Store in Neo4j (optional — gracefully skipped if Neo4j is offline)
    try:
        await create_document_node(
            document_id=document_id,
            title=parsed["title"],
            filename=parsed["filename"],
            file_type=parsed["file_type"],
        )
        await create_chunk_nodes(chunks)
        await extract_and_store_entities(chunks, document_id)
        logger.info("Neo4j graph updated for document %s", document_id)
    except Exception as exc:
        logger.warning(
            "Neo4j ingestion skipped for %s (Neo4j unavailable: %s)",
            document_id,
            type(exc).__name__,
        )

    logger.info("Ingestion complete: %d chunks stored for %s", count, file_path.name)
    return count
