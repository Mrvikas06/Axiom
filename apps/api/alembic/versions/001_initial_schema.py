"""Initial VERITAS PostgreSQL + pgvector schema, triggers, views

Revision ID: 001_initial_schema
Revises:
Create Date: 2026-12-03
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "api_keys",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("provider", sa.String(64), nullable=False),
        sa.Column("key_prefix", sa.String(16), nullable=False),
        sa.Column("encrypted_key", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "research_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("topic", sa.Text(), nullable=False),
        sa.Column("depth", sa.String(32), nullable=False, server_default="standard"),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("budget_tokens", sa.Integer(), nullable=False, server_default="120000"),
        sa.Column("tokens_used", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cost_usd", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("trust_score", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'auditing', 'done', 'failed')",
            name="ck_research_runs_status",
        ),
    )
    op.create_index("ix_research_runs_status", "research_runs", ["status"])

    op.create_table(
        "sub_questions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("research_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column(
            "parent_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("sub_questions.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.create_index("ix_sub_questions_run_id", "sub_questions", ["run_id"])
    op.create_index("ix_sub_questions_status", "sub_questions", ["status"])

    op.create_table(
        "agent_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("research_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("agent_name", sa.String(64), nullable=False),
        sa.Column("event_type", sa.String(64), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_agent_events_run_id", "agent_events", ["run_id"])
    op.create_index(
        "ix_agent_events_payload_gin", "agent_events", ["payload"], postgresql_using="gin"
    )

    op.create_table(
        "sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("research_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("domain", sa.String(255), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("author", sa.String(255), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fetched_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("source_type", sa.String(32), nullable=False, server_default="news"),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("clean_text", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(384), nullable=True),
        sa.Column("credibility_score", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("credibility_reasons", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("bias_label", sa.String(64), nullable=False, server_default="unknown"),
        sa.Column("origin_group_id", sa.String(128), nullable=False),
        sa.UniqueConstraint("run_id", "url", name="uq_sources_run_url"),
        sa.CheckConstraint(
            "credibility_score >= 0 AND credibility_score <= 100",
            name="ck_sources_credibility_range",
        ),
        sa.CheckConstraint(
            "source_type IN ('gov', 'academic', 'news', 'ngo', 'corporate', 'blog', 'social')",
            name="ck_sources_source_type",
        ),
    )
    op.create_index("ix_sources_run_id", "sources", ["run_id"])
    op.create_index("ix_sources_domain", "sources", ["domain"])
    op.execute(
        "CREATE INDEX ix_sources_embedding_hnsw ON sources USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);"
    )

    op.create_table(
        "claims",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("research_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "sub_question_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("sub_questions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("entity", sa.String(255), nullable=True),
        sa.Column("claim_date", sa.String(64), nullable=True),
        sa.Column("embedding", Vector(384), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="unverified"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("cluster_id", sa.String(128), nullable=True),
        sa.Column("created_by_agent", sa.String(64), nullable=False, server_default="extractor"),
        sa.CheckConstraint(
            "status IN ('verified', 'partial', 'unverified', 'disputed')",
            name="ck_claims_status",
        ),
        sa.CheckConstraint("confidence >= 0.0 AND confidence <= 1.0", name="ck_claims_confidence"),
    )
    op.create_index("ix_claims_run_id", "claims", ["run_id"])
    op.create_index("ix_claims_status", "claims", ["status"])
    op.create_index("ix_claims_cluster_id", "claims", ["cluster_id"])
    op.execute(
        "CREATE INDEX ix_claims_embedding_hnsw ON claims USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);"
    )

    op.create_table(
        "evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "claim_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("claims.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("sources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column("char_start", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("char_end", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("stance", sa.String(32), nullable=False, server_default="supports"),
        sa.Column("entailment_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("audited", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("audit_passed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("audited_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("claim_id", "source_id", "quote", name="uq_evidence_claim_source_quote"),
        sa.CheckConstraint("stance IN ('supports', 'refutes', 'neutral')", name="ck_evidence_stance"),
    )
    op.create_index("ix_evidence_claim_id", "evidence", ["claim_id"])
    op.create_index("ix_evidence_source_id", "evidence", ["source_id"])

    op.create_table(
        "conflicts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("research_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("cluster_id", sa.String(128), nullable=False),
        sa.Column(
            "claim_a_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("claims.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "claim_b_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("claims.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("cause", sa.String(64), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("severity", sa.String(32), nullable=False, server_default="medium"),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "cause IN ('date', 'definition', 'data', 'methodology', 'genuine_disagreement')",
            name="ck_conflicts_cause",
        ),
    )
    op.create_index("ix_conflicts_run_id", "conflicts", ["run_id"])
    op.create_index("ix_conflicts_cluster_id", "conflicts", ["cluster_id"])

    op.create_table(
        "report_sections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("research_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("section_type", sa.String(32), nullable=False),
        sa.Column("order", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(255), nullable=False, server_default=""),
        sa.Column("content_md", sa.Text(), nullable=False),
        sa.Column("section_confidence", sa.Float(), nullable=False, server_default="0.0"),
        sa.CheckConstraint(
            "section_type IN ('summary', 'finding', 'conflict', 'appendix', 'methodology', 'limitations')",
            name="ck_report_sections_type",
        ),
    )
    op.create_index("ix_report_sections_run_id", "report_sections", ["run_id"])

    op.create_table(
        "report_citations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "section_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("report_sections.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sentence_index", sa.Integer(), nullable=False),
        sa.Column(
            "claim_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("claims.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "evidence_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("evidence.id", ondelete="CASCADE"),
            nullable=False,
        ),
    )
    op.create_index("ix_report_citations_section_id", "report_citations", ["section_id"])

    op.create_table(
        "critic_findings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "run_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("research_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("finding_type", sa.String(32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("triggered_extra_round", sa.Boolean(), nullable=False, server_default="false"),
        sa.CheckConstraint(
            "finding_type IN ('gap', 'weak_source', 'missing_view', 'circular_cite')",
            name="ck_critic_findings_type",
        ),
    )
    op.create_index("ix_critic_findings_run_id", "critic_findings", ["run_id"])

    # Trigger: verified claim requires >= 2 supporting evidence rows from different origin_group_id
    op.execute(
        """
        CREATE OR REPLACE FUNCTION enforce_verified_claim_origins()
        RETURNS TRIGGER AS $$
        DECLARE
            distinct_origins INTEGER;
        BEGIN
            IF NEW.status = 'verified' THEN
                SELECT COUNT(DISTINCT s.origin_group_id)
                INTO distinct_origins
                FROM evidence e
                JOIN sources s ON s.id = e.source_id
                WHERE e.claim_id = NEW.id AND e.stance = 'supports';

                IF distinct_origins < 2 THEN
                    RAISE EXCEPTION 'Claim % cannot be verified: requires >= 2 supporting evidence rows from different origin_group_id (found %)', NEW.id, distinct_origins;
                END IF;
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;

        CREATE TRIGGER trg_claims_verified_origins
        BEFORE INSERT OR UPDATE OF status ON claims
        FOR EACH ROW
        EXECUTE FUNCTION enforce_verified_claim_origins();
        """
    )

    # View: v_run_summary
    op.execute(
        """
        CREATE OR REPLACE VIEW v_run_summary AS
        SELECT
            r.id AS run_id,
            r.topic,
            r.status,
            r.trust_score,
            COUNT(DISTINCT c.id) FILTER (WHERE c.status = 'verified') AS verified_claims,
            COUNT(DISTINCT c.id) FILTER (WHERE c.status = 'partial') AS partial_claims,
            COUNT(DISTINCT c.id) FILTER (WHERE c.status = 'unverified') AS unverified_claims,
            COUNT(DISTINCT c.id) FILTER (WHERE c.status = 'disputed') AS disputed_claims,
            COUNT(DISTINCT cf.id) AS conflict_count,
            COALESCE(AVG(s.credibility_score), 0)::FLOAT AS avg_credibility
        FROM research_runs r
        LEFT JOIN claims c ON c.run_id = r.id
        LEFT JOIN conflicts cf ON cf.run_id = r.id
        LEFT JOIN sources s ON s.run_id = r.id
        GROUP BY r.id, r.topic, r.status, r.trust_score;
        """
    )

    # Materialized View: mv_evidence_graph_export
    op.execute(
        """
        CREATE MATERIALIZED VIEW mv_evidence_graph_export AS
        SELECT
            r.id AS run_id,
            COALESCE(
                (SELECT jsonb_agg(jsonb_build_object(
                    'id', c.id::text,
                    'type', 'claim',
                    'data', jsonb_build_object(
                        'text', c.text,
                        'status', c.status,
                        'confidence', c.confidence,
                        'cluster_id', c.cluster_id
                    )
                )) FROM claims c WHERE c.run_id = r.id),
                '[]'::jsonb
            ) AS claim_nodes,
            COALESCE(
                (SELECT jsonb_agg(jsonb_build_object(
                    'id', s.id::text,
                    'type', 'source',
                    'data', jsonb_build_object(
                        'title', s.title,
                        'domain', s.domain,
                        'credibility_score', s.credibility_score,
                        'source_type', s.source_type
                    )
                )) FROM sources s WHERE s.run_id = r.id),
                '[]'::jsonb
            ) AS source_nodes,
            COALESCE(
                (SELECT jsonb_agg(jsonb_build_object(
                    'id', e.id::text,
                    'source', e.source_id::text,
                    'target', e.claim_id::text,
                    'label', e.stance,
                    'data', jsonb_build_object('quote', e.quote, 'audit_passed', e.audit_passed)
                ))
                FROM evidence e
                JOIN claims c ON c.id = e.claim_id
                WHERE c.run_id = r.id),
                '[]'::jsonb
            ) AS edges
        FROM research_runs r;
        """
    )


def downgrade() -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS mv_evidence_graph_export;")
    op.execute("DROP VIEW IF EXISTS v_run_summary;")
    op.execute("DROP TRIGGER IF EXISTS trg_claims_verified_origins ON claims;")
    op.execute("DROP FUNCTION IF EXISTS enforce_verified_claim_origins();")

    for table in [
        "critic_findings",
        "report_citations",
        "report_sections",
        "conflicts",
        "evidence",
        "claims",
        "sources",
        "agent_events",
        "sub_questions",
        "research_runs",
        "api_keys",
        "users",
    ]:
        op.drop_table(table)
