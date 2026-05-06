from typing import Any
from backend.retrieval.vector_store import hybrid_search
from backend.retrieval.graph_store import multi_hop_query
from backend.retrieval.reranker import rerank
from backend.utils.logger import get_logger

logger = get_logger(__name__)


async def retrieve(
    query: str,
    top_k: int = 10,
    document_ids: list[str] | None = None,
    use_graph: bool = True,
    use_reranker: bool = True,
) -> list[dict[str, Any]]:
    """Combine vector, BM25, and graph results then rerank."""

    # Vector + BM25 hybrid from Qdrant
    vector_results = await hybrid_search(
        query=query,
        top_k=top_k,
        document_ids=document_ids,
    )

    graph_results: list[dict[str, Any]] = []
    if use_graph:
        # Extract key terms for graph traversal (first 3 capitalized words)
        import re

        key_terms = re.findall(r"\b[A-Z][a-z]+\b", query)
        if not key_terms:
            key_terms = query.split()[:3]

        for term in key_terms[:2]:
            try:
                hops = await multi_hop_query(term)
                for record in hops:
                    graph_results.append(
                        {
                            "chunk_id": record.get("chunk_id", ""),
                            "document_id": record.get("document_id", ""),
                            "text": record.get("text", ""),
                            "score": 0.5,  # baseline score for graph hits
                            "source": "graph",
                        }
                    )
            except Exception as exc:
                logger.debug("Graph multi-hop skipped for term %r: %s", term, exc)
                continue

    # Deduplicate by chunk_id
    seen_ids: set[str] = set()
    combined: list[dict[str, Any]] = []
    for chunk in vector_results + graph_results:
        cid = chunk.get("chunk_id", chunk.get("text", "")[:40])
        if cid not in seen_ids:
            seen_ids.add(cid)
            combined.append(chunk)

    if use_reranker and combined:
        combined = rerank(query, combined, top_k=top_k)

    logger.info(
        "Retrieved %d chunks (vector=%d, graph=%d) for query=%r",
        len(combined),
        len(vector_results),
        len(graph_results),
        query[:60],
    )
    return combined[:top_k]
