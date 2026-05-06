import json
import re
from groq import AsyncGroq
from backend.agents.state import AgentState
from backend.config import settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_groq = AsyncGroq(api_key=settings.groq_api_key)

SUPERVISOR_PROMPT = """\
You are a query routing supervisor for an enterprise knowledge base system.

Given the user query below, determine the best processing route:
- "document_research": The query asks about content in uploaded documents, facts, summaries, or explanations.
- "data_analysis": The query asks about relationships, entities, statistics, or structured data patterns.
- "direct_answer": The query is a general/conversational question that doesn't require document retrieval.

Return ONLY a JSON object with a single key "route" and no other text.
Example: {"route": "document_research"}

Query: {query}
"""


async def supervisor_node(state: AgentState) -> dict:
    query = state["query"]
    logger.info("Supervisor routing query: %r", query[:80])

    raw = ""
    try:
        response = await _groq.chat.completions.create(
            model=settings.groq_model,
            messages=[
                {"role": "user", "content": SUPERVISOR_PROMPT.format(query=query)}
            ],
            max_tokens=64,
            temperature=0,
        )
        raw = response.choices[0].message.content.strip()
        # Extract JSON even if wrapped in markdown
        if "```" in raw:
            raw = raw.split("```")[1].strip()
            if raw.startswith("json"):
                raw = raw[4:].strip()

        # Try JSON parse first
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            route = parsed.get("route", "document_research")
        elif isinstance(parsed, str):
            route = parsed  # LLM returned a bare string value
        else:
            route = "document_research"
    except (json.JSONDecodeError, Exception):
        # Regex fallback: look for route value anywhere in the text
        m = re.search(
            r"(document_research|data_analysis|direct_answer)", raw or ""
        )
        route = m.group(1) if m else "document_research"
        if not m:
            logger.warning("Supervisor LLM parse failed, raw=%r", (raw or "")[:80])

    valid_routes = {"document_research", "data_analysis", "direct_answer"}
    if route not in valid_routes:
        route = "document_research"

    logger.info("Supervisor routed to: %s", route)
    return {
        "route": route,
        "iteration_count": 1,
    }
