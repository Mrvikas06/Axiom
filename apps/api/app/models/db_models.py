import uuid
from datetime import datetime
from typing import Any, Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.db.session import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    api_keys: Mapped[list["ApiKey"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    runs: Mapped[list["ResearchRun"]] = relationship(back_populates="user")


class ApiKey(Base):
    __tablename__ = "api_keys"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(16), nullable=False)
    encrypted_key: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="api_keys")


class ResearchRun(Base):
    __tablename__ = "research_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    topic: Mapped[str] = mapped_column(Text, nullable=False)
    depth: Mapped[str] = mapped_column(String(32), nullable=False, default="standard")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    budget_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=120000)
    tokens_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    trust_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[Optional["User"]] = relationship(back_populates="runs")
    sub_questions: Mapped[list["SubQuestion"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    agent_events: Mapped[list["AgentEvent"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    sources: Mapped[list["Source"]] = relationship(back_populates="run", cascade="all, delete-orphan")
    claims: Mapped[list["Claim"]] = relationship(back_populates="run", cascade="all, delete-orphan")
    conflicts: Mapped[list["Conflict"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    report_sections: Mapped[list["ReportSection"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )
    critic_findings: Mapped[list["CriticFinding"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'auditing', 'done', 'failed')",
            name="ck_research_runs_status",
        ),
        Index("ix_research_runs_status", "status"),
    )


class SubQuestion(Base):
    __tablename__ = "sub_questions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sub_questions.id", ondelete="CASCADE"), nullable=True
    )

    run: Mapped["ResearchRun"] = relationship(back_populates="sub_questions")
    claims: Mapped[list["Claim"]] = relationship(back_populates="sub_question")

    __table_args__ = (
        Index("ix_sub_questions_run_id", "run_id"),
        Index("ix_sub_questions_status", "status"),
    )


class AgentEvent(Base):
    __tablename__ = "agent_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False
    )
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    run: Mapped["ResearchRun"] = relationship(back_populates="agent_events")

    __table_args__ = (
        Index("ix_agent_events_run_id", "run_id"),
        Index("ix_agent_events_payload_gin", "payload", postgresql_using="gin"),
    )


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False
    )
    url: Mapped[str] = mapped_column(Text, nullable=False)
    domain: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    author: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="news")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    clean_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[Optional[list[float]]] = mapped_column(
        Vector(settings.embedding_dim), nullable=True
    )
    credibility_score: Mapped[int] = mapped_column(Integer, nullable=False, default=50)
    credibility_reasons: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    bias_label: Mapped[str] = mapped_column(String(64), nullable=False, default="unknown")
    origin_group_id: Mapped[str] = mapped_column(String(128), nullable=False)

    run: Mapped["ResearchRun"] = relationship(back_populates="sources")
    evidence_items: Mapped[list["Evidence"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("run_id", "url", name="uq_sources_run_url"),
        CheckConstraint(
            "credibility_score >= 0 AND credibility_score <= 100",
            name="ck_sources_credibility_range",
        ),
        CheckConstraint(
            "source_type IN ('gov', 'academic', 'news', 'ngo', 'corporate', 'blog', 'social')",
            name="ck_sources_source_type",
        ),
        Index("ix_sources_run_id", "run_id"),
        Index("ix_sources_domain", "domain"),
        Index(
            "ix_sources_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False
    )
    sub_question_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sub_questions.id", ondelete="SET NULL"), nullable=True
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    entity: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    claim_date: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    embedding: Mapped[Optional[list[float]]] = mapped_column(
        Vector(settings.embedding_dim), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="unverified")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    cluster_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    created_by_agent: Mapped[str] = mapped_column(String(64), nullable=False, default="extractor")

    run: Mapped["ResearchRun"] = relationship(back_populates="claims")
    sub_question: Mapped[Optional["SubQuestion"]] = relationship(back_populates="claims")
    evidence_items: Mapped[list["Evidence"]] = relationship(
        back_populates="claim", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('verified', 'partial', 'unverified', 'disputed')",
            name="ck_claims_status",
        ),
        CheckConstraint("confidence >= 0.0 AND confidence <= 1.0", name="ck_claims_confidence"),
        Index("ix_claims_run_id", "run_id"),
        Index("ix_claims_status", "status"),
        Index("ix_claims_cluster_id", "cluster_id"),
        Index(
            "ix_claims_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )


class Evidence(Base):
    __tablename__ = "evidence"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    claim_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sources.id", ondelete="CASCADE"), nullable=False
    )
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    char_start: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    char_end: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stance: Mapped[str] = mapped_column(String(32), nullable=False, default="supports")
    entailment_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    audited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    audit_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    audited_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    claim: Mapped["Claim"] = relationship(back_populates="evidence_items")
    source: Mapped["Source"] = relationship(back_populates="evidence_items")

    __table_args__ = (
        UniqueConstraint("claim_id", "source_id", "quote", name="uq_evidence_claim_source_quote"),
        CheckConstraint("stance IN ('supports', 'refutes', 'neutral')", name="ck_evidence_stance"),
        Index("ix_evidence_claim_id", "claim_id"),
        Index("ix_evidence_source_id", "source_id"),
    )


class Conflict(Base):
    __tablename__ = "conflicts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False
    )
    cluster_id: Mapped[str] = mapped_column(String(128), nullable=False)
    claim_a_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False
    )
    claim_b_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False
    )
    cause: Mapped[str] = mapped_column(String(64), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="medium")
    resolution_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    run: Mapped["ResearchRun"] = relationship(back_populates="conflicts")

    __table_args__ = (
        CheckConstraint(
            "cause IN ('date', 'definition', 'data', 'methodology', 'genuine_disagreement')",
            name="ck_conflicts_cause",
        ),
        Index("ix_conflicts_run_id", "run_id"),
        Index("ix_conflicts_cluster_id", "cluster_id"),
    )


class ReportSection(Base):
    __tablename__ = "report_sections"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False
    )
    section_type: Mapped[str] = mapped_column(String(32), nullable=False)
    order: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    content_md: Mapped[str] = mapped_column(Text, nullable=False)
    section_confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    run: Mapped["ResearchRun"] = relationship(back_populates="report_sections")
    citations: Mapped[list["ReportCitation"]] = relationship(
        back_populates="section", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint(
            "section_type IN ('summary', 'finding', 'conflict', 'appendix', 'methodology', 'limitations')",
            name="ck_report_sections_type",
        ),
        Index("ix_report_sections_run_id", "run_id"),
    )


class ReportCitation(Base):
    __tablename__ = "report_citations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    section_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("report_sections.id", ondelete="CASCADE"), nullable=False
    )
    sentence_index: Mapped[int] = mapped_column(Integer, nullable=False)
    claim_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("claims.id", ondelete="CASCADE"), nullable=False
    )
    evidence_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("evidence.id", ondelete="CASCADE"), nullable=False
    )

    section: Mapped["ReportSection"] = relationship(back_populates="citations")

    __table_args__ = (Index("ix_report_citations_section_id", "section_id"),)


class CriticFinding(Base):
    __tablename__ = "critic_findings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("research_runs.id", ondelete="CASCADE"), nullable=False
    )
    finding_type: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    triggered_extra_round: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    run: Mapped["ResearchRun"] = relationship(back_populates="critic_findings")

    __table_args__ = (
        CheckConstraint(
            "finding_type IN ('gap', 'weak_source', 'missing_view', 'circular_cite')",
            name="ck_critic_findings_type",
        ),
        Index("ix_critic_findings_run_id", "run_id"),
    )
