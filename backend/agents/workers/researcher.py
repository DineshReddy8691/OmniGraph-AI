from backend.agents.state import AgentState
from backend.retrieval.hybrid_retriever import retrieve
from backend.utils.logger import get_logger

logger = get_logger(__name__)


async def researcher_node(state: AgentState) -> dict:
    query = state["query"]
    document_ids = state.get("document_ids")
    logger.info("Researcher: retrieving docs for query=%r", query[:60])

    try:
        docs = await retrieve(
            query=query,
            top_k=10,
            document_ids=document_ids,
            use_graph=True,
            use_reranker=True,
        )
    except Exception as exc:
        logger.error("Retrieval failed: %s", exc)
        docs = []

    return {
        "retrieved_docs": docs,
        "iteration_count": 1,
    }
