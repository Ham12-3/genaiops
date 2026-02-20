"""Ingest markdown/txt docs from disk, chunk, embed, and store in pgvector."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import Document
from openai import OpenAI
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import settings
from app.rag.schema import Base, DocumentChunk

logger = logging.getLogger(__name__)


def _read_docs(docs_dir: str) -> list[Document]:
    """Read .md and .txt files from the docs directory."""
    docs: list[Document] = []
    base = Path(docs_dir)
    if not base.exists():
        logger.warning("Docs directory %s does not exist", docs_dir)
        return docs
    for ext in ("*.md", "*.txt"):
        for path in base.rglob(ext):
            content = path.read_text(encoding="utf-8", errors="replace")
            docs.append(
                Document(text=content, metadata={"filename": str(path.relative_to(base))})
            )
    logger.info("Loaded %d documents from %s", len(docs), docs_dir)
    return docs


def _chunk_docs(docs: list[Document]) -> list[dict]:
    """Split documents into chunks with metadata."""
    splitter = SentenceSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    chunks: list[dict] = []
    for doc in docs:
        nodes = splitter.get_nodes_from_documents([doc])
        for i, node in enumerate(nodes):
            chunks.append(
                {
                    "filename": doc.metadata["filename"],
                    "chunk_index": i,
                    "text": node.get_content(),
                }
            )
    logger.info("Created %d chunks", len(chunks))
    return chunks


def _embed_texts(texts: list[str]) -> list[list[float]]:
    """Get embeddings from OpenAI in batches."""
    client = OpenAI(api_key=settings.openai_api_key)
    embeddings: list[list[float]] = []
    batch_size = 100
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        resp = client.embeddings.create(model=settings.embedding_model, input=batch)
        embeddings.extend([d.embedding for d in resp.data])
    return embeddings


def run_ingestion(docs_dir: str | None = None) -> int:
    """Main ingestion pipeline. Returns number of chunks stored."""
    docs_dir = docs_dir or settings.docs_dir
    engine = create_engine(settings.sync_database_url)

    # Ensure pgvector extension and tables exist
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.commit()
    Base.metadata.create_all(engine)

    docs = _read_docs(docs_dir)
    if not docs:
        logger.warning("No documents found to ingest")
        return 0

    chunks = _chunk_docs(docs)
    texts = [c["text"] for c in chunks]
    embeddings = _embed_texts(texts)

    with Session(engine) as session:
        # Clear existing chunks to allow re-ingestion
        session.query(DocumentChunk).delete()
        for chunk, emb in zip(chunks, embeddings):
            session.add(
                DocumentChunk(
                    filename=chunk["filename"],
                    chunk_index=chunk["chunk_index"],
                    text=chunk["text"],
                    embedding=emb,
                )
            )
        session.commit()

    logger.info("Ingested %d chunks into database", len(chunks))
    return len(chunks)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    count = run_ingestion()
    print(f"Ingested {count} chunks")
