from typing import Literal
from langgraph.graph import StateGraph, END
from backend.agents.state import AgentState
from backend.agents.supervisor import supervisor_node
from backend.agents.workers.researcher import researcher_node
from backend.agents.workers.analyst import analyst_node
from backend.agents.workers.verifier import verifier_node
from backend.agents.crag import crag_grader_node, web_search_node
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_compiled_graph = None


async def answer_node(state: AgentState) -> dict:
    """Synthesize the final answer with inline citations."""
    from groq import AsyncGroq
    from backend.config import settings

    groq = AsyncGroq(api_key=settings.groq_api_key)
    query = state["query"]
    docs = state.get("retrieved_docs", [])
    web_results = state.get("web_results", [])
    all_sources = docs + web_results

    if not all_sources:
        return {
            "agent_response": "I could not find relevant information to answer your question.",
            "citations": [],
            "sources": [],
            "tokens_used": 0,
            "cost_estimate": 0.0,
            "iteration_count": 1,
        }

    context_parts = []
    sources_out = []
    for i, doc in enumerate(all_sources[:8], 1):
        text = doc.get("text", "")[:600]
        context_parts.append(f"[{i}] {text}")
        sources_out.append(
            {
                "index": i,
                "chunk_id": doc.get("chunk_id", ""),
                "document_id": doc.get("document_id", ""),
                "text": text,
                "score": doc.get("score", 0),
                "url": doc.get("url"),
                "title": doc.get("title"),
            }
        )

    context = "\n\n".join(context_parts)
    prompt = f"""\
You are an expert knowledge assistant. Answer the user's question using ONLY the provided context.
Use inline citations like [1], [2] referring to the numbered sources.
If the context doesn't contain the answer, say so clearly.

Context:
{context}

Question: {query}

Answer (with citations):"""

    response = await groq.chat.completions.create(
        model=settings.groq_model,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=1024,
        temperature=0.2,
    )

    answer = response.choices[0].message.content.strip()
    tokens = response.usage.total_tokens if response.usage else 0

    import re
    citation_indices = list(set(int(m) for m in re.findall(r"\[(\d+)\]", answer)))
    citations = [
        sources_out[i - 1]["chunk_id"]
        for i in citation_indices
        if 1 <= i <= len(sources_out)
    ]

    # Groq pricing: llama-3.3-70b-versatile ~$0.59/1M input + $0.79/1M output tokens (approx)
    cost_estimate = round(tokens * 0.0000007, 6)

    return {
        "agent_response": answer,
        "citations": citations,
        "sources": sources_out,
        "tokens_used": tokens,
        "cost_estimate": cost_estimate,
        "iteration_count": 1,
    }


def _route_after_supervisor(state: AgentState) -> Literal["researcher", "answer"]:
    route = state.get("route", "document_research")
    if route == "direct_answer":
        return "answer"
    return "researcher"


def _route_after_crag(state: AgentState) -> Literal["web_search", "analyst"]:
    if state.get("needs_web_search"):
        return "web_search"
    return "analyst"


def _route_after_analyst(state: AgentState) -> Literal["answer"]:
    return "answer"


def _route_after_verifier(state: AgentState) -> Literal["end"]:
    return "end"


def build_graph() -> StateGraph:
    graph = StateGraph(AgentState)

    graph.add_node("supervisor", supervisor_node)
    graph.add_node("researcher", researcher_node)
    graph.add_node("crag_grader", crag_grader_node)
    graph.add_node("web_search", web_search_node)
    graph.add_node("analyst", analyst_node)
    graph.add_node("answer", answer_node)
    graph.add_node("verifier", verifier_node)

    graph.set_entry_point("supervisor")

    graph.add_conditional_edges(
        "supervisor",
        _route_after_supervisor,
        {"researcher": "researcher", "answer": "answer"},
    )
    graph.add_edge("researcher", "crag_grader")
    graph.add_conditional_edges(
        "crag_grader",
        _route_after_crag,
        {"web_search": "web_search", "analyst": "analyst"},
    )
    graph.add_edge("web_search", "analyst")
    graph.add_edge("analyst", "answer")
    graph.add_edge("answer", "verifier")
    graph.add_edge("verifier", END)

    return graph


def get_compiled_graph():
    global _compiled_graph
    if _compiled_graph is None:
        graph = build_graph()
        _compiled_graph = graph.compile()
        logger.info("LangGraph pipeline compiled")
    return _compiled_graph


async def run_pipeline(
    query: str,
    document_ids: list[str] | None = None,
) -> AgentState:
    graph = get_compiled_graph()
    initial_state: AgentState = {
        "query": query,
        "document_ids": document_ids,
        "retrieved_docs": [],
        "relevance_scores": [],
        "needs_web_search": False,
        "web_results": [],
        "agent_response": "",
        "citations": [],
        "sources": [],
        "verification_passed": False,
        "verification_reason": "",
        "hitl_required": False,
        "cost_estimate": 0.0,
        "tokens_used": 0,
        "iteration_count": 0,
        "route": "document_research",
        "error": None,
    }
    result = await graph.ainvoke(initial_state)
    return result
