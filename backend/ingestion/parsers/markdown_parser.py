from pathlib import Path
from typing import Any
import re
from backend.utils.logger import get_logger

logger = get_logger(__name__)


def parse_markdown(file_path: str | Path) -> dict[str, Any]:
    """Extract text and metadata from a Markdown file."""
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"Markdown file not found: {file_path}")

    raw = file_path.read_text(encoding="utf-8")

    # Extract title from first H1
    title_match = re.search(r"^#\s+(.+)$", raw, re.MULTILINE)
    title = title_match.group(1).strip() if title_match else file_path.stem

    # Strip frontmatter
    frontmatter: dict[str, str] = {}
    if raw.startswith("---"):
        parts = raw.split("---", 2)
        if len(parts) >= 3:
            fm_block = parts[1]
            raw = parts[2]
            for line in fm_block.splitlines():
                if ":" in line:
                    k, _, v = line.partition(":")
                    frontmatter[k.strip()] = v.strip()

    author = frontmatter.get("author", "Unknown")

    # Split into sections by heading
    sections = re.split(r"\n(?=#{1,3} )", raw)
    pages: list[dict[str, Any]] = []
    for idx, section in enumerate(sections, start=1):
        text = section.strip()
        if text:
            pages.append(
                {
                    "page_number": idx,
                    "text": text,
                    "char_count": len(text),
                }
            )

    logger.info("Parsed Markdown %s: %d sections", file_path.name, len(pages))

    return {
        "title": title,
        "author": author,
        "filename": file_path.name,
        "file_type": "markdown",
        "total_pages": len(pages),
        "pages": pages,
        "full_text": raw.strip(),
    }
