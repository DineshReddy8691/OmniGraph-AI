from typing import Any
import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from backend.config import settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_splitter = RecursiveCharacterTextSplitter(
    chunk_size=settings.chunk_size,
    chunk_overlap=settings.chunk_overlap,
    separators=["\n\n", "\n", ". ", " ", ""],
)

_embed_model: SentenceTransformer | None = None


def _get_embed_model() -> SentenceTransformer:
    global _embed_model
    if _embed_model is None:
        _embed_model = SentenceTransformer(settings.embedding_model)
    return _embed_model


def recursive_chunk(
    parsed_doc: dict[str, Any], document_id: str
) -> list[dict[str, Any]]:
    """Split parsed document pages into overlapping text chunks."""
    chunks: list[dict[str, Any]] = []
    for page in parsed_doc["pages"]:
        raw_chunks = _splitter.split_text(page["text"])
        for idx, chunk_text in enumerate(raw_chunks):
            chunks.append(
                {
                    "document_id": document_id,
                    "text": chunk_text,
                    "page_number": page["page_number"],
                    "chunk_index": idx,
                    "metadata": {
                        "title": parsed_doc["title"],
                        "author": parsed_doc["author"],
                        "filename": parsed_doc["filename"],
                        "file_type": parsed_doc["file_type"],
                        "page_number": page["page_number"],
                    },
                }
            )
    logger.info("Recursive chunking: %d chunks from %s", len(chunks), parsed_doc["filename"])
    return chunks


def semantic_merge_chunks(
    chunks: list[dict[str, Any]], similarity_threshold: float = 0.85
) -> list[dict[str, Any]]:
    """Merge consecutive chunks whose embeddings are highly similar."""
    if len(chunks) <= 1:
        return chunks

    model = _get_embed_model()
    texts = [c["text"] for c in chunks]
    embeddings = model.encode(texts, normalize_embeddings=True)

    merged: list[dict[str, Any]] = []
    current = chunks[0].copy()
    current_emb = embeddings[0]

    for i in range(1, len(chunks)):
        sim = float(np.dot(current_emb, embeddings[i]))
        if sim >= similarity_threshold:
            # Merge with current
            current["text"] = current["text"] + " " + chunks[i]["text"]
            current_emb = embeddings[i]  # slide window
        else:
            merged.append(current)
            current = chunks[i].copy()
            current_emb = embeddings[i]

    merged.append(current)
    logger.info(
        "Semantic merge: %d → %d chunks (threshold=%.2f)",
        len(chunks),
        len(merged),
        similarity_threshold,
    )
    return merged


def chunk_document(
    parsed_doc: dict[str, Any], document_id: str, use_semantic_merge: bool = True
) -> list[dict[str, Any]]:
    chunks = recursive_chunk(parsed_doc, document_id)
    if use_semantic_merge:
        chunks = semantic_merge_chunks(chunks)
    return chunks
