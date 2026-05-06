import pytest
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(autouse=True)
def mock_db_session():
    """Mock the database session for all tests that don't need a real DB."""
    mock_session = AsyncMock()
    mock_session.commit = AsyncMock()
    mock_session.rollback = AsyncMock()
    mock_session.close = AsyncMock()
    mock_session.flush = AsyncMock()

    async def mock_get_db():
        yield mock_session

    with patch("backend.database.session.get_db", mock_get_db):
        yield mock_session


@pytest.fixture(autouse=True)
def mock_startup():
    """Prevent actual service connections during tests."""
    with patch("backend.database.session.init_db", new_callable=AsyncMock), \
         patch("backend.retrieval.vector_store.ensure_collection", new_callable=AsyncMock), \
         patch("backend.retrieval.graph_store.ensure_constraints", new_callable=AsyncMock), \
         patch("backend.agents.graph.get_compiled_graph", return_value=MagicMock()), \
         patch("backend.ml.cost_model.load_model", return_value=MagicMock()):
        yield
