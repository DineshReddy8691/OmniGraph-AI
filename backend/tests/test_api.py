import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from httpx import AsyncClient, ASGITransport
from backend.main import app


@pytest.fixture
async def client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_list_documents_empty(client: AsyncClient):
    with patch("backend.api.routes.documents.list_documents", new_callable=AsyncMock) as mock_list:
        mock_list.return_value = []
        with patch("backend.database.session.get_db") as mock_db:
            mock_db.return_value.__aenter__ = AsyncMock(return_value=MagicMock())
            mock_db.return_value.__aexit__ = AsyncMock(return_value=None)
            response = await client.get("/api/documents")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_query_empty_string(client: AsyncClient):
    response = await client.post("/api/query", json={"query": ""})
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_query_endpoint(client: AsyncClient):
    mock_pipeline_result = {
        "agent_response": "Machine learning is a method of data analysis [1].",
        "citations": ["chunk-1"],
        "sources": [{"index": 1, "text": "ML is about data analysis.", "chunk_id": "chunk-1", "document_id": "doc-1", "score": 0.9}],
        "cost_estimate": 0.0001,
        "tokens_used": 150,
        "verification_passed": True,
        "verification_reason": "Grounded",
        "hitl_required": False,
        "needs_web_search": False,
        "iteration_count": 3,
    }

    with patch("backend.api.routes.query.run_pipeline", new_callable=AsyncMock) as mock_pipeline, \
         patch("backend.api.routes.query.predict_cost", return_value=0.0001), \
         patch("backend.api.routes.query.create_query_log", new_callable=AsyncMock) as mock_log, \
         patch("backend.api.routes.query.upsert_cost_record", new_callable=AsyncMock), \
         patch("backend.api.routes.query.create_human_review", new_callable=AsyncMock), \
         patch("backend.api.routes.query.evaluate_and_store", new_callable=AsyncMock) as mock_ragas:

        mock_pipeline.return_value = mock_pipeline_result
        mock_log.return_value = MagicMock(id="test-query-id")
        mock_ragas.return_value = {"faithfulness": 0.9, "answer_relevancy": 0.85, "context_precision": 0.8}

        response = await client.post(
            "/api/query",
            json={"query": "What is machine learning?"},
        )

    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert "citations" in data
    assert "cost_estimate" in data
    assert data["verification_status"] is True


@pytest.mark.asyncio
async def test_analytics_costs(client: AsyncClient):
    with patch("backend.api.routes.analytics.get_cost_records", new_callable=AsyncMock) as mock_records:
        mock_records.return_value = []
        response = await client.get("/api/analytics/costs")
    assert response.status_code == 200
    data = response.json()
    assert "records" in data
    assert "total_cost" in data


@pytest.mark.asyncio
async def test_analytics_ragas(client: AsyncClient):
    with patch("backend.api.routes.analytics.get_avg_ragas_scores", new_callable=AsyncMock) as mock_scores:
        mock_scores.return_value = {"faithfulness": 0.85, "answer_relevancy": 0.82, "context_precision": 0.78}
        response = await client.get("/api/analytics/ragas")
    assert response.status_code == 200
    data = response.json()
    assert "avg_scores" in data


@pytest.mark.asyncio
async def test_pending_reviews(client: AsyncClient):
    with patch("backend.api.routes.hitl.list_pending_reviews", new_callable=AsyncMock) as mock_pending:
        mock_pending.return_value = []
        response = await client.get("/api/review/pending")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
