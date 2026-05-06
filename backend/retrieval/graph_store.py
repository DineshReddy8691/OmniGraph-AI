from typing import Any
from neo4j import AsyncGraphDatabase, AsyncDriver
from backend.config import settings
from backend.utils.logger import get_logger

logger = get_logger(__name__)

_driver: AsyncDriver | None = None


def get_driver() -> AsyncDriver:
    global _driver
    if _driver is None:
        _driver = AsyncGraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
        )
    return _driver


async def close_driver() -> None:
    global _driver
    if _driver:
        await _driver.close()
        _driver = None


async def ensure_constraints() -> None:
    driver = get_driver()
    async with driver.session() as session:
        await session.run(
            "CREATE CONSTRAINT document_id IF NOT EXISTS "
            "FOR (d:Document) REQUIRE d.id IS UNIQUE"
        )
        await session.run(
            "CREATE CONSTRAINT chunk_id IF NOT EXISTS "
            "FOR (c:Chunk) REQUIRE c.id IS UNIQUE"
        )
        await session.run(
            "CREATE CONSTRAINT entity_id IF NOT EXISTS "
            "FOR (e:Entity) REQUIRE e.id IS UNIQUE"
        )


async def create_document_node(
    document_id: str, title: str, filename: str, file_type: str
) -> None:
    driver = get_driver()
    async with driver.session() as session:
        await session.run(
            """
            MERGE (d:Document {id: $id})
            SET d.title = $title,
                d.filename = $filename,
                d.file_type = $file_type
            """,
            id=document_id,
            title=title,
            filename=filename,
            file_type=file_type,
        )


async def create_chunk_nodes(chunks: list[dict[str, Any]]) -> None:
    driver = get_driver()
    async with driver.session() as session:
        for chunk in chunks:
            await session.run(
                """
                MERGE (c:Chunk {id: $chunk_id})
                SET c.text = $text,
                    c.page_number = $page_number,
                    c.document_id = $document_id
                WITH c
                MATCH (d:Document {id: $document_id})
                MERGE (d)-[:CONTAINS]->(c)
                """,
                chunk_id=chunk["chunk_id"],
                text=chunk["text"][:2000],  # cap for graph storage
                page_number=chunk.get("page_number", 0),
                document_id=chunk["document_id"],
            )


def _extract_entities_spacy(text: str) -> list[dict[str, str]]:
    """Extract named entities using spaCy if available, else regex fallback."""
    try:
        import spacy

        nlp = spacy.load("en_core_web_sm")
        doc = nlp(text[:5000])
        return [
            {"text": ent.text, "label": ent.label_}
            for ent in doc.ents
            if ent.label_ in {"ORG", "PERSON", "GPE", "PRODUCT", "EVENT", "LAW", "WORK_OF_ART"}
        ]
    except Exception:
        import re

        # Regex fallback: capitalized multi-word phrases
        matches = re.findall(r"\b([A-Z][a-z]+ (?:[A-Z][a-z]+ )*[A-Z][a-z]+)\b", text)
        return [{"text": m, "label": "UNKNOWN"} for m in set(matches)][:20]


async def extract_and_store_entities(
    chunks: list[dict[str, Any]], document_id: str
) -> None:
    driver = get_driver()
    async with driver.session() as session:
        for chunk in chunks:
            entities = _extract_entities_spacy(chunk["text"])
            for entity in entities:
                entity_id = f"{entity['label']}:{entity['text'].lower()}"
                await session.run(
                    """
                    MERGE (e:Entity {id: $entity_id})
                    SET e.text = $text, e.label = $label
                    WITH e
                    MATCH (c:Chunk {id: $chunk_id})
                    MERGE (c)-[:MENTIONS]->(e)
                    """,
                    entity_id=entity_id,
                    text=entity["text"],
                    label=entity["label"],
                    chunk_id=chunk["chunk_id"],
                )

    logger.info("Stored entities for document %s", document_id)


async def multi_hop_query(entity_text: str, hops: int = 2) -> list[dict[str, Any]]:
    """Traverse the graph to find related chunks via entity co-mentions."""
    driver = get_driver()
    async with driver.session() as session:
        result = await session.run(
            f"""
            MATCH (e:Entity)
            WHERE toLower(e.text) CONTAINS toLower($entity)
            MATCH (e)<-[:MENTIONS]-(c:Chunk)
            OPTIONAL MATCH (c)-[:MENTIONS]->(e2:Entity)<-[:MENTIONS]-(c2:Chunk)
            RETURN DISTINCT c.id AS chunk_id,
                            c.text AS text,
                            c.document_id AS document_id,
                            collect(DISTINCT e.text)[..5] AS entities
            LIMIT 10
            """,
            entity=entity_text,
        )
        records = await result.data()
        return records


async def delete_document_graph(document_id: str) -> None:
    driver = get_driver()
    async with driver.session() as session:
        await session.run(
            """
            MATCH (d:Document {id: $doc_id})
            OPTIONAL MATCH (d)-[:CONTAINS]->(c:Chunk)
            OPTIONAL MATCH (c)-[:MENTIONS]->(e:Entity)
            DETACH DELETE d, c
            """,
            doc_id=document_id,
        )
    logger.info("Deleted graph nodes for document %s", document_id)
