from pathlib import Path
from typing import Any
import fitz  # PyMuPDF
from backend.utils.logger import get_logger

logger = get_logger(__name__)


def parse_pdf(file_path: str | Path) -> dict[str, Any]:
    """Extract text and metadata from a PDF file page by page."""
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"PDF not found: {file_path}")

    doc = fitz.open(str(file_path))
    pages: list[dict[str, Any]] = []

    metadata = doc.metadata or {}
    title = metadata.get("title") or file_path.stem
    author = metadata.get("author") or "Unknown"

    for page_num, page in enumerate(doc, start=1):
        text = page.get_text("text").strip()
        if not text:
            continue
        pages.append(
            {
                "page_number": page_num,
                "text": text,
                "char_count": len(text),
            }
        )

    doc.close()
    logger.info("Parsed PDF %s: %d pages with text", file_path.name, len(pages))

    return {
        "title": title,
        "author": author,
        "filename": file_path.name,
        "file_type": "pdf",
        "total_pages": len(pages),
        "pages": pages,
        "full_text": "\n\n".join(p["text"] for p in pages),
    }
