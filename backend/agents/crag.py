import json
from groq import AsyncGroq
from backend.agents.state import AgentState
from backend.config import settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_groq = AsyncGroq(api_key=settings.groq_api_key)

RELEVANCE_PROMPT = """\
Query: {query}

Document excerpt:
{doc_text}

Is this document relevant to the query? Respond with JSON only:
{{"relevant": true/false, "score": 0.0-1.0}}
"""


async def _score_document(query: str, doc: dict) -> float:
    text = doc.get("text", "")[:600]
    try:
        response = await _groq.chat.completions.create(
            model=settings.groq_model,
            messages=[
                {
                    "role": "user",
                    "content": RELEVANCE_PROMPT.format(query=query, doc_text=text),
                }
            ],
            max_tokens=64,
            temperature=0,
        )
        raw = response.choices[0].message.content.strip()
        if "```" in raw:
            raw = raw.split("```")[1].strip()
            if raw.startswith("json"):
                raw = raw[4:].strip()
        data = json.loads(raw)
        return float(data.get("score", 0.5))
    except Exception as exc:
        logger.warning("CRAG grader LLM failed for doc: %s", exc)
        return 0.5


async def crag_grader_node(state: AgentState) -> dict:
    query = state["query"]
    docs = state.get("retrieved_docs", [])
    logger.info("CRAG grader: scoring %d docs", len(docs))

    if not docs:
        return {
            "relevance_scores": [],
            "needs_web_search": True,
            "iteration_count": 1,
        }

    # Score first 5 docs (to save API calls)
    scores_to_compute = docs[:5]
    import asyncio

    scores = await asyncio.gather(
        *[_score_document(query, doc) for doc in scores_to_compute]
    )
    all_scores = list(scores) + [0.5] * (len(docs) - len(scores_to_compute))

    avg_score = sum(scores) / len(scores) if scores else 0.0
    needs_web_search = avg_score < settings.relevance_threshold

    logger.info(
        "CRAG: avg_relevance=%.2f needs_web_search=%s", avg_score, needs_web_search
    )
    return {
        "relevance_scores": all_scores,
        "needs_web_search": needs_web_search,
        "iteration_count": 1,
    }


async def web_search_node(state: AgentState) -> dict:
    query = state["query"]
    logger.info("Web search fallback for query=%r", query[:60])

    web_results: list[dict] = []
    if settings.tavily_api_key:
        try:
            from tavily import AsyncTavilyClient

            client = AsyncTavilyClient(api_key=settings.tavily_api_key)
            response = await client.search(query=query, max_results=5)
            for r in response.get("results", []):
                web_results.append(
                    {
                        "text": r.get("content", ""),
                        "chunk_id": r.get("url", ""),
                        "document_id": "web",
                        "score": r.get("score", 0.5),
                        "source": "web",
                        "url": r.get("url", ""),
                        "title": r.get("title", ""),
                    }
                )
        except Exception as exc:
            logger.warning("Tavily web search failed: %s", exc)
    else:
        logger.info("No Tavily API key — skipping web search")

    existing = state.get("retrieved_docs", [])
    combined = web_results + existing

    return {
        "retrieved_docs": combined[:10],
        "web_results": web_results,
        "iteration_count": 1,
    }
