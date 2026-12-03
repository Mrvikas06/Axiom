import asyncio
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sse_starlette.sse import EventSourceResponse

from app.agents.pipeline import run_veritas_pipeline
from app.db.session import get_db
from app.models import (
    AgentEvent,
    Claim,
    Conflict,
    Evidence,
    ReportSection,
    ResearchRun,
    Source,
)
from app.models.schemas import (
    AgentEventOut,
    ClaimOut,
    ConflictOut,
    EvidenceGraphResponse,
    GraphEdge,
    GraphNode,
    ReportSectionOut,
    RunCreateRequest,
    RunResponse,
    SourceOut,
)
from app.services.streaming import sse_generator
from app.tools.export import export_json_bundle, export_markdown, export_pdf_bytes

app = FastAPI(title="VERITAS API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "veritas-api"}


@app.get("/api/runs", response_model=list[RunResponse])
async def list_runs(db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(ResearchRun).order_by(ResearchRun.created_at.desc()))
    return res.scalars().all()


@app.post("/api/runs", response_model=RunResponse, status_code=201)
async def create_run(payload: RunCreateRequest, db: AsyncSession = Depends(get_db)):
    run = ResearchRun(
        topic=payload.topic,
        depth=payload.depth,
        budget_tokens=payload.budget_tokens,
        status="queued",
    )
    db.add(run)
    await db.commit()
    await db.refresh(run)
    asyncio.create_task(run_veritas_pipeline(run.id))
    return run


@app.get("/api/runs/{run_id}", response_model=RunResponse)
async def get_run(run_id: UUID, db: AsyncSession = Depends(get_db)):
    run = await db.get(ResearchRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@app.get("/api/runs/{run_id}/events")
async def stream_run_events(run_id: UUID):
    return EventSourceResponse(sse_generator(run_id))


@app.get("/api/runs/{run_id}/events/history", response_model=list[AgentEventOut])
async def get_run_events_history(run_id: UUID, db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(AgentEvent).where(AgentEvent.run_id == run_id).order_by(AgentEvent.created_at.asc())
    )
    return res.scalars().all()


@app.get("/api/runs/{run_id}/claims", response_model=list[ClaimOut])
async def get_run_claims(run_id: UUID, db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(Claim)
        .where(Claim.run_id == run_id)
        .options(selectinload(Claim.evidence_items).selectinload(Evidence.source))
    )
    return res.scalars().all()


@app.get("/api/runs/{run_id}/conflicts", response_model=list[ConflictOut])
async def get_run_conflicts(run_id: UUID, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Conflict).where(Conflict.run_id == run_id))
    return res.scalars().all()


@app.get("/api/runs/{run_id}/sources", response_model=list[SourceOut])
async def get_run_sources(run_id: UUID, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(Source).where(Source.run_id == run_id))
    return res.scalars().all()


@app.get("/api/runs/{run_id}/report", response_model=list[ReportSectionOut])
async def get_run_report(run_id: UUID, db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(ReportSection)
        .where(ReportSection.run_id == run_id)
        .options(selectinload(ReportSection.citations))
        .order_by(ReportSection.order.asc())
    )
    return res.scalars().all()


@app.get("/api/runs/{run_id}/graph", response_model=EvidenceGraphResponse)
async def get_evidence_graph(run_id: UUID, db: AsyncSession = Depends(get_db)):
    claims_res = await db.execute(
        select(Claim).where(Claim.run_id == run_id).options(selectinload(Claim.evidence_items))
    )
    sources_res = await db.execute(select(Source).where(Source.run_id == run_id))
    claims = claims_res.scalars().all()
    sources = sources_res.scalars().all()

    nodes: list[GraphNode] = []
    edges: list[GraphEdge] = []

    for idx, src in enumerate(sources):
        nodes.append(
            GraphNode(
                id=str(src.id),
                type="source",
                data={
                    "title": src.title,
                    "domain": src.domain,
                    "credibility_score": src.credibility_score,
                    "source_type": src.source_type,
                    "url": src.url,
                },
                position={"x": 80.0, "y": float(idx * 130)},
            )
        )

    for idx, cl in enumerate(claims):
        nodes.append(
            GraphNode(
                id=str(cl.id),
                type="claim",
                data={
                    "text": cl.text,
                    "status": cl.status,
                    "confidence": cl.confidence,
                    "cluster_id": cl.cluster_id,
                },
                position={"x": 520.0, "y": float(idx * 110)},
            )
        )
        for ev in cl.evidence_items:
            edges.append(
                GraphEdge(
                    id=str(ev.id),
                    source=str(ev.source_id),
                    target=str(cl.id),
                    label=ev.stance,
                    data={"quote": ev.quote, "audit_passed": ev.audit_passed},
                )
            )

    return EvidenceGraphResponse(run_id=run_id, nodes=nodes, edges=edges)


@app.get("/api/runs/{run_id}/export/{fmt}")
async def export_run(run_id: UUID, fmt: str, db: AsyncSession = Depends(get_db)):
    run = await db.get(ResearchRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    sections = (
        await db.execute(select(ReportSection).where(ReportSection.run_id == run_id))
    ).scalars().all()
    claims = (await db.execute(select(Claim).where(Claim.run_id == run_id))).scalars().all()
    conflicts = (
        await db.execute(select(Conflict).where(Conflict.run_id == run_id))
    ).scalars().all()
    sources = (await db.execute(select(Source).where(Source.run_id == run_id))).scalars().all()

    if fmt == "md":
        content = export_markdown(run, sections, claims, conflicts, sources)
        return Response(content=content, media_type="text/markdown")
    if fmt == "json":
        content = export_json_bundle(run, sections, claims, conflicts, sources)
        return Response(content=content, media_type="application/json")
    if fmt == "pdf":
        pdf_bytes = export_pdf_bytes(run, sections)
        return Response(content=pdf_bytes, media_type="application/pdf")
    raise HTTPException(status_code=400, detail="Unsupported export format")
