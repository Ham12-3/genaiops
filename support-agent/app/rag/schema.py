"""Database models for document chunks and session memory."""

from __future__ import annotations

from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Column, DateTime, Integer, String, Text, func
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


class Base(DeclarativeBase):
    pass


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    filename = Column(String(512), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)
    text = Column(Text, nullable=False)
    embedding = Column(Vector(settings.embedding_dim), nullable=False)
    created_at = Column(DateTime, server_default=func.now())


class SessionMemory(Base):
    __tablename__ = "session_memory"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(256), nullable=False, unique=True, index=True)
    summary = Column(Text, nullable=False, default="")
    turn_count = Column(Integer, nullable=False, default=0)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=datetime.utcnow)
