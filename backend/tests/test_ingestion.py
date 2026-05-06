import os
import tempfile
import pytest
from pathlib import Path
from backend.ingestion.chunker import recursive_chunk, semantic_merge_chunks
from backend.ingestion.metadata_tagger import tag_chunks
from backend.ingestion.parsers.markdown_parser import parse_markdown


@pytest.fixture
def sample_markdown_file(tmp_path: Path) -> Path:
    content = """---
author: Test Author
---
# Test Document

## Introduction
This is the introduction section with some important text about machine learning and AI.

## Methods
We used various methods including neural networks and statistical analysis to process the data.

## Results
The results show significant improvement over baseline by 25 percent accuracy gain.

## Conclusion
In conclusion this research demonstrates the effectiveness of our approach for enterprise use cases.
"""
    file = tmp_path / "test.md"
    file.write_text(content, encoding="utf-8")
    return file


def test_parse_markdown(sample_markdown_file: Path):
    parsed = parse_markdown(sample_markdown_file)
    assert parsed["title"] == "Test Document"
    assert parsed["author"] == "Test Author"
    assert parsed["file_type"] == "markdown"
    assert len(parsed["pages"]) > 0
    assert parsed["full_text"]


def test_recursive_chunk(sample_markdown_file: Path):
    parsed = parse_markdown(sample_markdown_file)
    chunks = recursive_chunk(parsed, "test-doc-id")
    assert len(chunks) > 0
    for chunk in chunks:
        assert "text" in chunk
        assert "document_id" in chunk
        assert chunk["document_id"] == "test-doc-id"
        assert len(chunk["text"]) <= 600  # allow some slack from the splitter


def test_tag_chunks(sample_markdown_file: Path):
    parsed = parse_markdown(sample_markdown_file)
    chunks = recursive_chunk(parsed, "test-doc-id")
    tagged = tag_chunks(chunks, "test-doc-id")
    assert len(tagged) == len(chunks)
    for chunk in tagged:
        assert "chunk_id" in chunk
        assert "word_count" in chunk
        assert chunk["word_count"] > 0
        assert len(chunk["chunk_id"]) == 32  # SHA256 truncated


def test_semantic_merge_reduces_chunks(sample_markdown_file: Path):
    parsed = parse_markdown(sample_markdown_file)
    # Make many small chunks by using small chunk size
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    splitter = RecursiveCharacterTextSplitter(chunk_size=100, chunk_overlap=10)
    chunks = []
    for page in parsed["pages"]:
        for i, text in enumerate(splitter.split_text(page["text"])):
            chunks.append(
                {
                    "text": text,
                    "document_id": "test-doc-id",
                    "page_number": page["page_number"],
                    "chunk_index": i,
                    "metadata": {},
                }
            )
    if len(chunks) > 1:
        merged = semantic_merge_chunks(chunks, similarity_threshold=0.7)
        assert len(merged) <= len(chunks)
