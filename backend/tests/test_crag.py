import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from backend.agents.state import AgentState


def _make_state(**overrides) -> AgentState:
    base: AgentState = {
        "query": "What is machine learning?",
        "document_ids": None,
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
    base.update(overrides)
    return base


@pytest.mark.asyncio
async def test_crag_grader_empty_docs():
    from backend.agents.crag import crag_grader_node

    state = _make_state(retrieved_docs=[])
    result = await crag_grader_node(state)
    assert result["needs_web_search"] is True
    assert result["relevance_scores"] == []


@pytest.mark.asyncio
async def test_crag_grader_high_relevance():
    from backend.agents.crag import crag_grader_node

    docs = [
        {"chunk_id": f"c{i}", "text": "Machine learning is a subset of AI.", "score": 0.9}
        for i in range(3)
    ]
    state = _make_state(retrieved_docs=docs)

    mock_response = MagicMock()
    mock_response.choices = [MagicMock(message=MagicMock(content='{"relevant": true, "score": 0.9}'))]

    with patch("backend.agents.crag._groq") as mock_groq:
        mock_groq.chat.completions.create = AsyncMock(return_value=mock_response)
        result = await crag_grader_node(state)

    assert result["needs_web_search"] is False
    assert len(result["relevance_scores"]) > 0


@pytest.mark.asyncio
async def test_crag_grader_low_relevance():
    from backend.agents.crag import crag_grader_node

    docs = [
        {"chunk_id": f"c{i}", "text": "The price of bread in 1920.", "score": 0.2}
        for i in range(3)
    ]
    state = _make_state(
        query="Explain transformer neural networks",
        retrieved_docs=docs,
    )

    mock_response = MagicMock()
    mock_response.choices = [MagicMock(message=MagicMock(content='{"relevant": false, "score": 0.1}'))]

    with patch("backend.agents.crag._groq") as mock_groq:
        mock_groq.chat.completions.create = AsyncMock(return_value=mock_response)
        result = await crag_grader_node(state)

    assert result["needs_web_search"] is True


@pytest.mark.asyncio
async def test_verifier_no_answer():
    from backend.agents.workers.verifier import verifier_node

    state = _make_state(agent_response="", retrieved_docs=[])
    result = await verifier_node(state)
    assert result["verification_passed"] is False
    assert result["hitl_required"] is True


@pytest.mark.asyncio
async def test_verifier_grounded_answer():
    from backend.agents.workers.verifier import verifier_node

    docs = [
        {"text": "Machine learning enables computers to learn from data without being explicitly programmed."}
    ]
    state = _make_state(
        agent_response="Machine learning enables computers to learn from data [1].",
        retrieved_docs=docs,
    )

    mock_response = MagicMock()
    mock_response.choices = [
        MagicMock(
            message=MagicMock(
                content='{"grounded": true, "confidence": 0.95, "reason": "Answer is fully grounded."}'
            )
        )
    ]

    with patch("backend.agents.workers.verifier._groq") as mock_groq:
        mock_groq.chat.completions.create = AsyncMock(return_value=mock_response)
        result = await verifier_node(state)

    assert result["verification_passed"] is True
    assert result["hitl_required"] is False
