from typing import Any
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_cross_encoder = None


def _get_cross_encoder():
    global _cross_encoder
    if _cross_encoder is None:
        try:
            from sentence_transformers import CrossEncoder

            _cross_encoder = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
            logger.info("Loaded cross-encoder reranker")
        except Exception as exc:
            logger.warning("Cross-encoder unavailable (%s), using score passthrough", exc)
    return _cross_encoder


def rerank(
    query: str,
    chunks: list[dict[str, Any]],
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Rerank retrieved chunks using a cross-encoder."""
    if not chunks:
        return chunks

    encoder = _get_cross_encoder()
    if encoder is None:
        return chunks[:top_k]

    pairs = [(query, c["text"]) for c in chunks]
    try:
        scores = encoder.predict(pairs)
        scored = list(zip(chunks, scores))
        scored.sort(key=lambda x: x[1], reverse=True)
        reranked = []
        for chunk, score in scored[:top_k]:
            enriched = chunk.copy()
            enriched["rerank_score"] = round(float(score), 4)
            reranked.append(enriched)
        logger.info("Reranked %d → %d chunks", len(chunks), len(reranked))
        return reranked
    except Exception as exc:
        logger.warning("Reranking failed: %s", exc)
        return chunks[:top_k]
