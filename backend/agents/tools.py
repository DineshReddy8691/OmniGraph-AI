from langchain_core.tools import tool
from backend.retrieval.hybrid_retriever import retrieve
from backend.retrieval.graph_store import multi_hop_query


@tool
async def search_documents(query: str, top_k: int = 5) -> str:
    """Search uploaded knowledge base documents for relevant information."""
    results = await retrieve(query=query, top_k=top_k)
    if not results:
        return "No relevant documents found."
    parts = []
    for i, r in enumerate(results, 1):
        text = r.get("text", "")[:400]
        parts.append(f"[{i}] {text}")
    return "\n\n".join(parts)


@tool
async def graph_entity_search(entity: str) -> str:
    """Search the knowledge graph for chunks mentioning the given entity."""
    results = await multi_hop_query(entity)
    if not results:
        return f"No graph data found for entity: {entity}"
    parts = []
    for r in results[:5]:
        text = r.get("text", "")[:400]
        entities = ", ".join(r.get("entities", []))
        parts.append(f"Text: {text}\nRelated entities: {entities}")
    return "\n\n---\n\n".join(parts)
