"""Vector store helpers using the sync QdrantClient + asyncio.to_thread().

The qdrant-client async API dropped .search() in v1.7+ (replaced by
query_points()).  Rather than chase the API churn, we use the stable sync
QdrantClient and run every DB call in a thread pool so the FastAPI event
loop stays unblocked.
"""
import asyncio
from typing import Any
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    SparseVectorParams,
    SparseIndexParams,
    NamedVector,
    NamedSparseVector,
    SparseVector,
    Filter,
    FieldCondition,
    MatchValue,
)
from sentence_transformers import SentenceTransformer
from backend.config import settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_client: QdrantClient | None = None
_embed_model: SentenceTransformer | None = None


def _get_embed_model() -> SentenceTransformer:
    global _embed_model
    if _embed_model is None:
        _embed_model = SentenceTransformer(settings.embedding_model)
    return _embed_model


def get_qdrant_client() -> QdrantClient:
    global _client
    if _client is None:
        _client = QdrantClient(url=settings.qdrant_url)
    return _client


def _ensure_collection_sync() -> None:
    client = get_qdrant_client()
    names = [c.name for c in client.get_collections().collections]
    if settings.qdrant_collection_name not in names:
        client.create_collection(
            collection_name=settings.qdrant_collection_name,
            vectors_config={
                "dense": VectorParams(
                    size=settings.embedding_dim,
                    distance=Distance.COSINE,
                )
            },
            sparse_vectors_config={
                "sparse": SparseVectorParams(
                    index=SparseIndexParams(on_disk=False)
                )
            },
        )
        logger.info("Created Qdrant collection: %s", settings.qdrant_collection_name)


async def ensure_collection() -> None:
    await asyncio.to_thread(_ensure_collection_sync)


def _bm25_sparse_vector(text: str, vocab_size: int = 30000) -> SparseVector:
    """Approximate BM25 sparse vector using term frequencies."""
    from collections import Counter
    import re

    tokens = re.findall(r"\w+", text.lower())
    tf = Counter(tokens)
    total = sum(tf.values())

    indices: list[int] = []
    values: list[float] = []
    for token, count in tf.items():
        idx = hash(token) % vocab_size
        tf_val = count / max(total, 1)
        idf_approx = 1.0  # simplified — real BM25 needs corpus stats
        indices.append(abs(idx))
        values.append(float(tf_val * idf_approx))

    return SparseVector(indices=indices, values=values)


def _upsert_chunks_sync(chunks: list[dict[str, Any]]) -> int:
    _ensure_collection_sync()
    client = get_qdrant_client()
    model = _get_embed_model()

    texts = [c["text"] for c in chunks]
    embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)

    points: list[PointStruct] = []
    for chunk, embedding in zip(chunks, embeddings):
        sparse = _bm25_sparse_vector(chunk["text"])
        point = PointStruct(
            id=abs(hash(chunk["chunk_id"])) % (2**63),
            vector={
                "dense": embedding.tolist(),
                "sparse": sparse,
            },
            payload={
                "chunk_id": chunk["chunk_id"],
                "document_id": chunk["document_id"],
                "text": chunk["text"],
                "page_number": chunk.get("page_number", 0),
                **chunk.get("metadata", {}),
            },
        )
        points.append(point)

    client.upsert(
        collection_name=settings.qdrant_collection_name,
        points=points,
    )
    logger.info("Upserted %d points to Qdrant", len(points))
    return len(points)


async def upsert_chunks(chunks: list[dict[str, Any]]) -> int:
    """Encode and upsert chunks into Qdrant (runs in thread pool)."""
    return await asyncio.to_thread(_upsert_chunks_sync, chunks)


def _hybrid_search_sync(
    query: str,
    top_k: int = 10,
    document_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    _ensure_collection_sync()
    client = get_qdrant_client()
    model = _get_embed_model()

    dense_emb = model.encode([query], normalize_embeddings=True)[0].tolist()
    sparse_vec = _bm25_sparse_vector(query)

    qdrant_filter = None
    if document_ids:
        qdrant_filter = Filter(
            must=[
                FieldCondition(
                    key="document_id",
                    match=MatchValue(value=doc_id),
                )
                for doc_id in document_ids
            ]
        )

    # qdrant-client 1.7+ replaced .search() with .query_points()
    dense_response = client.query_points(
        collection_name=settings.qdrant_collection_name,
        query=dense_emb,
        using="dense",
        limit=top_k,
        query_filter=qdrant_filter,
        with_payload=True,
    )
    dense_results = dense_response.points

    sparse_response = client.query_points(
        collection_name=settings.qdrant_collection_name,
        query=sparse_vec,
        using="sparse",
        limit=top_k,
        query_filter=qdrant_filter,
        with_payload=True,
    )
    sparse_results = sparse_response.points

    # Reciprocal Rank Fusion
    scores: dict[str, float] = {}
    payloads: dict[str, dict] = {}

    for rank, hit in enumerate(dense_results):
        key = str(hit.id)
        scores[key] = scores.get(key, 0) + 1 / (rank + 1 + 60)
        payloads[key] = hit.payload or {}

    for rank, hit in enumerate(sparse_results):
        key = str(hit.id)
        scores[key] = scores.get(key, 0) + 1 / (rank + 1 + 60)
        if key not in payloads:
            payloads[key] = hit.payload or {}

    sorted_ids = sorted(scores, key=lambda k: scores[k], reverse=True)[:top_k]

    return [
        {
            **payloads[k],
            "score": round(scores[k], 4),
        }
        for k in sorted_ids
    ]


async def hybrid_search(
    query: str,
    top_k: int = 10,
    document_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Run hybrid dense + sparse search and merge results (runs in thread pool)."""
    return await asyncio.to_thread(_hybrid_search_sync, query, top_k, document_ids)


def _delete_by_document_id_sync(document_id: str) -> None:
    client = get_qdrant_client()
    from qdrant_client.models import FilterSelector

    client.delete(
        collection_name=settings.qdrant_collection_name,
        points_selector=FilterSelector(
            filter=Filter(
                must=[
                    FieldCondition(
                        key="document_id", match=MatchValue(value=document_id)
                    )
                ]
            )
        ),
    )
    logger.info("Deleted Qdrant points for document_id=%s", document_id)


async def delete_by_document_id(document_id: str) -> None:
    await asyncio.to_thread(_delete_by_document_id_sync, document_id)
