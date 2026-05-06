import json
from groq import AsyncGroq
from backend.agents.state import AgentState
from backend.retrieval.graph_store import multi_hop_query
from backend.config import settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_groq = AsyncGroq(api_key=settings.groq_api_key)

CYPHER_GEN_PROMPT = """\
You are a Neo4j Cypher expert. Generate a Cypher query to answer this question using the graph schema below.

Schema:
- (Document {{id, title, filename}})
- (Chunk {{id, text, page_number, document_id}})
- (Entity {{id, text, label}})
- Relationships: (Document)-[:CONTAINS]->(Chunk), (Chunk)-[:MENTIONS]->(Entity)

Question: {query}

Return ONLY the Cypher query, no explanations.
"""


async def analyst_node(state: AgentState) -> dict:
    query = state["query"]
    logger.info("Analyst: processing structured query=%r", query[:60])

    # Extract key entities from query for multi-hop
    import re
    entities = re.findall(r"\b[A-Z][a-z]{2,}\b", query)
    graph_chunks: list[dict] = []

    for entity in entities[:3]:
        try:
            results = await multi_hop_query(entity)
            for r in results:
                graph_chunks.append(
                    {
                        "chunk_id": r.get("chunk_id", ""),
                        "document_id": r.get("document_id", ""),
                        "text": r.get("text", ""),
                        "score": 0.6,
                        "source": "graph_analysis",
                        "entities": r.get("entities", []),
                    }
                )
        except Exception as exc:
            logger.warning("Graph multi-hop failed for entity=%s: %s", entity, exc)

    existing = state.get("retrieved_docs", [])
    existing_ids = {d.get("chunk_id") for d in existing}

    new_chunks = [c for c in graph_chunks if c.get("chunk_id") not in existing_ids]
    combined = existing + new_chunks

    return {
        "retrieved_docs": combined[:15],
        "iteration_count": 1,
    }
