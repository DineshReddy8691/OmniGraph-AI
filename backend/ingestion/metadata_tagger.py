import hashlib
from typing import Any
from backend.utils.logger import get_logger

logger = get_logger(__name__)


def tag_chunks(
    chunks: list[dict[str, Any]], document_id: str
) -> list[dict[str, Any]]:
    """Enrich each chunk with a stable chunk_id and computed metadata."""
    tagged: list[dict[str, Any]] = []
    for i, chunk in enumerate(chunks):
        text = chunk["text"]
        chunk_id = hashlib.sha256(
            f"{document_id}:{i}:{text[:64]}".encode()
        ).hexdigest()[:32]

        word_count = len(text.split())
        avg_word_len = (
            sum(len(w) for w in text.split()) / max(word_count, 1)
        )
        sentence_count = max(1, text.count(". ") + text.count("! ") + text.count("? "))
        complexity_score = round(avg_word_len * sentence_count / max(word_count, 1), 4)

        enriched = chunk.copy()
        enriched["chunk_id"] = chunk_id
        enriched["chunk_index"] = i
        enriched["word_count"] = word_count
        enriched["complexity_score"] = complexity_score
        enriched["metadata"] = {
            **chunk.get("metadata", {}),
            "chunk_id": chunk_id,
            "word_count": word_count,
            "complexity_score": complexity_score,
        }
        tagged.append(enriched)

    logger.info("Tagged %d chunks for document %s", len(tagged), document_id)
    return tagged
