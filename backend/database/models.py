from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    DateTime,
    Text,
    JSON,
    ForeignKey,
    func,
)
from sqlalchemy.orm import DeclarativeBase, relationship
import uuid


class Base(DeclarativeBase):
    pass


def generate_uuid() -> str:
    return str(uuid.uuid4())


class Document(Base):
    __tablename__ = "documents"

    id = Column(String, primary_key=True, default=generate_uuid)
    filename = Column(String(512), nullable=False)
    original_name = Column(String(512), nullable=False)
    file_type = Column(String(32), nullable=False)
    file_size = Column(Integer, nullable=False)
    chunk_count = Column(Integer, default=0)
    status = Column(String(32), default="processing")  # processing|ready|failed
    metadata_ = Column("metadata", JSON, default=dict)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

    queries = relationship("QueryLog", back_populates="document")


class QueryLog(Base):
    __tablename__ = "query_logs"

    id = Column(String, primary_key=True, default=generate_uuid)
    query = Column(Text, nullable=False)
    answer = Column(Text)
    citations = Column(JSON, default=list)
    sources = Column(JSON, default=list)
    document_id = Column(String, ForeignKey("documents.id"), nullable=True)
    cost_estimate = Column(Float, default=0.0)
    actual_cost = Column(Float, default=0.0)
    tokens_used = Column(Integer, default=0)
    verification_passed = Column(Boolean, default=False)
    hitl_required = Column(Boolean, default=False)
    needs_web_search = Column(Boolean, default=False)
    iteration_count = Column(Integer, default=0)
    response_time_ms = Column(Integer, default=0)
    model_name = Column(String(128), default="llama3-70b-8192")
    created_at = Column(DateTime, server_default=func.now())

    document = relationship("Document", back_populates="queries")
    evaluation = relationship("Evaluation", back_populates="query_log", uselist=False)
    review = relationship("HumanReview", back_populates="query_log", uselist=False)


class Evaluation(Base):
    __tablename__ = "evaluations"

    id = Column(String, primary_key=True, default=generate_uuid)
    query_log_id = Column(String, ForeignKey("query_logs.id"), nullable=False)
    faithfulness = Column(Float)
    answer_relevancy = Column(Float)
    context_precision = Column(Float)
    context_recall = Column(Float)
    raw_scores = Column(JSON, default=dict)
    created_at = Column(DateTime, server_default=func.now())

    query_log = relationship("QueryLog", back_populates="evaluation")


class HumanReview(Base):
    __tablename__ = "human_reviews"

    id = Column(String, primary_key=True, default=generate_uuid)
    query_log_id = Column(String, ForeignKey("query_logs.id"), nullable=False)
    status = Column(String(32), default="pending")  # pending|approved|corrected
    original_answer = Column(Text)
    corrected_answer = Column(Text)
    reviewer_notes = Column(Text)
    reviewed_at = Column(DateTime)
    created_at = Column(DateTime, server_default=func.now())

    query_log = relationship("QueryLog", back_populates="review")


class CostRecord(Base):
    __tablename__ = "cost_records"

    id = Column(String, primary_key=True, default=generate_uuid)
    date = Column(DateTime, nullable=False)
    predicted_cost = Column(Float, default=0.0)
    actual_cost = Column(Float, default=0.0)
    query_count = Column(Integer, default=0)
    tokens_used = Column(Integer, default=0)
    model_name = Column(String(128))
    created_at = Column(DateTime, server_default=func.now())
