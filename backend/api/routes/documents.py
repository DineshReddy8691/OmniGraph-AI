import os
import uuid
import shutil
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException, BackgroundTasks, Depends
from sqlalchemy.orm import Session
from pydantic import BaseModel
from backend.database.session import get_db, get_sync_session
from backend.database.crud import (
    create_document,
    list_documents,
    get_document,
    delete_document,
    update_document_status,
)
from backend.ingestion.pipeline import ingest_document
from backend.retrieval.vector_store import delete_by_document_id
from backend.retrieval.graph_store import delete_document_graph
from backend.utils.logger import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/api/documents", tags=["documents"])

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)

ALLOWED_TYPES = {"application/pdf": "pdf", "text/markdown": "markdown", "text/plain": "markdown"}


class DocumentResponse(BaseModel):
    id: str
    filename: str
    original_name: str
    file_type: str
    file_size: int
    chunk_count: int
    status: str
    created_at: str

    class Config:
        from_attributes = True


async def _run_ingestion(file_path: Path, document_id: str, file_type: str, db_url: str) -> None:
    """Background task: ingest document and update DB status.

    IMPORTANT: Must never re-raise exceptions.  Starlette background tasks
    that propagate exceptions cause FastAPI's AsyncExitStack to roll back
    the *main* request session, losing the document record entirely.
    """
    from backend.database.session import AsyncSessionLocal

    try:
        count = await ingest_document(file_path, document_id, file_type)
        status = "ready"
    except Exception as exc:
        logger.error("Ingestion failed for doc %s: %s", document_id, exc, exc_info=False)
        count = 0
        status = "failed"

    # Write status update in its own session — isolated from main request session
    try:
        async with AsyncSessionLocal() as session:
            await update_document_status(session, document_id, status, count)
    except Exception as exc:
        logger.error("Failed to update doc status for %s: %s", document_id, exc)


@router.post("/upload", status_code=201)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
):
    """Upload a document. Uses get_sync_session() directly (not Depends(get_db))
    so the DB commit is guaranteed before the response is returned and before
    the background ingestion task runs.
    """
    file_ext = Path(file.filename or "").suffix.lower().lstrip(".")

    if file_ext == "pdf":
        file_type = "pdf"
    elif file_ext in ("md", "markdown"):
        file_type = "markdown"
    else:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type: {file_ext}. Supported: pdf, md, markdown",
        )

    document_id = str(uuid.uuid4())
    safe_name = f"{document_id}.{file_ext}"
    save_path = UPLOAD_DIR / safe_name

    content = await file.read()
    file_size = len(content)
    save_path.write_bytes(content)

    # Use sync session directly — the 'with' block commits on exit,
    # guaranteeing the record is visible before we queue the background task.
    with get_sync_session() as db:
        await create_document(
            db,
            {
                "id": document_id,
                "filename": safe_name,
                "original_name": file.filename or safe_name,
                "file_type": file_type,
                "file_size": file_size,
                "status": "processing",
            },
        )
    # Session committed and closed — document is durable in PostgreSQL now

    background_tasks.add_task(
        _run_ingestion, save_path, document_id, file_type, ""
    )

    logger.info("Queued ingestion for %s (id=%s)", file.filename, document_id)
    return {
        "document_id": document_id,
        "filename": file.filename,
        "status": "processing",
        "file_size": file_size,
    }


@router.get("")
async def list_all_documents(db: Session = Depends(get_db)):
    docs = await list_documents(db)
    return [
        {
            "id": d.id,
            "filename": d.original_name,
            "file_type": d.file_type,
            "file_size": d.file_size,
            "chunk_count": d.chunk_count,
            "status": d.status,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in docs
    ]


@router.get("/{document_id}")
async def get_document_detail(document_id: str, db: Session = Depends(get_db)):
    doc = await get_document(db, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "id": doc.id,
        "filename": doc.original_name,
        "file_type": doc.file_type,
        "file_size": doc.file_size,
        "chunk_count": doc.chunk_count,
        "status": doc.status,
        "metadata": doc.metadata_,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
    }


@router.delete("/{document_id}", status_code=204)
async def delete_document_endpoint(document_id: str, db: Session = Depends(get_db)):
    doc = await get_document(db, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete from vector store + graph
    try:
        await delete_by_document_id(document_id)
        await delete_document_graph(document_id)
    except Exception as exc:
        logger.warning("Failed to remove doc from stores: %s", exc)

    # Delete file
    file_path = UPLOAD_DIR / doc.filename
    if file_path.exists():
        file_path.unlink()

    deleted = await delete_document(db, document_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found")
