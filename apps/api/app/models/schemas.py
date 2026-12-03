from datetime import datetime
from typing import Any, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RunCreateRequest(BaseModel):
    topic: str = Field(..., min_length=5, max_length=500)
    depth: Literal["quick", "standard", "deep"] = "standard"
    budget_tokens: int = Field(default=120000, ge=10000, le=500000)


class RunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    topic: str
    depth: str
    status: str
    budget_tokens: int
    tokens_used: int
    cost_usd: float
    trust_score: Optional[float] = None
    created_at: datetime
    finished_at: Optional[datetime] = None


class SubQuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    text: str
    priority: int
    status: str
    parent_id: Optional[UUID] = None


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    url: str
    domain: str
    title: str
    author: Optional[str] = None
    published_at: Optional[datetime] = None
    source_type: str
    credibility_score: int
    credibility_reasons: dict[str, Any]
    bias_label: str
    origin_group_id: str


class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    claim_id: UUID
    source_id: UUID
    quote: str
    char_start: int
    char_end: int
    stance: str
    entailment_score: float
    audited: bool
    audit_passed: bool
    source: Optional[SourceOut] = None


class ClaimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    sub_question_id: Optional[UUID] = None
    text: str
    entity: Optional[str] = None
    claim_date: Optional[str] = None
    status: str
    confidence: float
    cluster_id: Optional[str] = None
    created_by_agent: str
    evidence_items: list[EvidenceOut] = []


class ConflictOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    cluster_id: str
    claim_a_id: UUID
    claim_b_id: UUID
    cause: str
    explanation: str
    severity: str
    resolution_note: Optional[str] = None


class ReportCitationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    section_id: UUID
    sentence_index: int
    claim_id: UUID
    evidence_id: UUID


class ReportSectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    section_type: str
    order: int
    title: str
    content_md: str
    section_confidence: float
    citations: list[ReportCitationOut] = []


class CriticFindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    finding_type: str
    description: str
    triggered_extra_round: bool


class AgentEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    agent_name: str
    event_type: str
    payload: dict[str, Any]
    created_at: datetime


class GraphNode(BaseModel):
    id: str
    type: str
    data: dict[str, Any]
    position: dict[str, float]


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    label: Optional[str] = None
    data: dict[str, Any] = {}


class EvidenceGraphResponse(BaseModel):
    run_id: UUID
    nodes: list[GraphNode]
    edges: list[GraphEdge]
