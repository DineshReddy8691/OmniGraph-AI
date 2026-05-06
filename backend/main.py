import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.config import settings
from backend.database.session import init_db
from backend.retrieval.vector_store import ensure_collection
from backend.retrieval.graph_store import ensure_constraints, close_driver
from backend.agents.graph import get_compiled_graph
from backend.ml.cost_model import load_model
from backend.api.routes import documents, query, analytics, hitl
from backend.utils.logger import get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting OmniGraph AI backend...")

    # Initialize databases
    await init_db()
    logger.info("PostgreSQL initialized")

    try:
        await ensure_collection()
        logger.info("Qdrant collection ready")
    except Exception as exc:
        logger.warning("Qdrant not available: %s", exc)

    try:
        await ensure_constraints()
        logger.info("Neo4j constraints set")
    except Exception as exc:
        logger.warning("Neo4j not available: %s", exc)

    # Pre-compile agent graph
    try:
        get_compiled_graph()
        logger.info("LangGraph pipeline ready")
    except Exception as exc:
        logger.warning("LangGraph init failed: %s", exc)

    # Load ML cost model (trains if missing)
    try:
        load_model()
        logger.info("Cost model loaded")
    except Exception as exc:
        logger.warning("Cost model init failed: %s", exc)

    # Save graph visualization
    try:
        graph = get_compiled_graph()
        png_bytes = graph.get_graph().draw_mermaid_png()
        os.makedirs("docs", exist_ok=True)
        with open("docs/agent_graph.png", "wb") as f:
            f.write(png_bytes)
        logger.info("Agent graph saved to docs/agent_graph.png")
    except Exception as exc:
        logger.warning("Graph visualization skipped: %s", exc)

    logger.info("OmniGraph AI is ready")
    yield

    # Shutdown
    await close_driver()
    logger.info("OmniGraph AI shutdown complete")


app = FastAPI(
    title="OmniGraph AI",
    description="Enterprise Knowledge Copilot with Corrective RAG and Multi-Agent Workflows",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)
app.include_router(query.router)
app.include_router(analytics.router)
app.include_router(hitl.router)


@app.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


@app.get("/")
async def root():
    return {
        "name": "OmniGraph AI",
        "description": "Enterprise Knowledge Copilot",
        "docs": "/docs",
    }
