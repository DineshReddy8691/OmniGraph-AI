import json
from groq import AsyncGroq
from backend.agents.state import AgentState
from backend.config import settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_groq = AsyncGroq(api_key=settings.groq_api_key)

VERIFY_PROMPT = """\
You are a fact-checking agent. Your task is to verify whether the generated answer is grounded in the provided context.

Context (retrieved document excerpts):
{context}

Generated Answer:
{answer}

Does this answer ONLY use information that is explicitly present or directly inferable from the context?
Respond with JSON only:
{{"grounded": true/false, "confidence": 0.0-1.0, "reason": "brief explanation"}}
"""


async def verifier_node(state: AgentState) -> dict:
    answer = state.get("agent_response", "")
    docs = state.get("retrieved_docs", [])
    logger.info("Verifier: checking answer grounding")

    if not answer:
        return {
            "verification_passed": False,
            "verification_reason": "No answer generated",
            "hitl_required": True,
            "iteration_count": 1,
        }

    context = "\n\n".join(
        f"[{i+1}] {d.get('text', '')[:400]}" for i, d in enumerate(docs[:5])
    )
    if not context:
        return {
            "verification_passed": False,
            "verification_reason": "No retrieved context",
            "hitl_required": True,
            "iteration_count": 1,
        }

    try:
        response = await _groq.chat.completions.create(
            model=settings.groq_model,
            messages=[
                {
                    "role": "user",
                    "content": VERIFY_PROMPT.format(context=context, answer=answer),
                }
            ],
            max_tokens=256,
            temperature=0,
        )
        raw = response.choices[0].message.content.strip()
        if "```" in raw:
            raw = raw.split("```")[1].strip()
            if raw.startswith("json"):
                raw = raw[4:].strip()

        data = json.loads(raw)
        grounded = bool(data.get("grounded", False))
        confidence = float(data.get("confidence", 0.5))
        reason = data.get("reason", "")
    except Exception as exc:
        logger.warning("Verifier LLM failed: %s", exc)
        grounded = True
        confidence = 0.5
        reason = "Verification unavailable"

    hitl_required = not grounded or confidence < settings.confidence_threshold
    logger.info(
        "Verification: grounded=%s confidence=%.2f hitl_required=%s",
        grounded,
        confidence,
        hitl_required,
    )
    return {
        "verification_passed": grounded,
        "verification_reason": reason,
        "hitl_required": hitl_required,
        "iteration_count": 1,
    }
