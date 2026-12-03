import io
import json
from typing import Any

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.models import Claim, Conflict, ReportSection, ResearchRun, Source


def export_markdown(
    run: ResearchRun,
    sections: list[ReportSection],
    claims: list[Claim],
    conflicts: list[Conflict],
    sources: list[Source],
) -> str:
    lines = [
        f"# VERITAS Report: {run.topic}",
        f"- **Status:** {run.status}",
        f"- **Trust Score:** {run.trust_score or 0:.2f}",
        f"- **Claims:** {len(claims)} | **Sources:** {len(sources)} | **Conflicts:** {len(conflicts)}",
        "",
    ]
    for sec in sorted(sections, key=lambda s: s.order):
        lines.append(f"## {sec.title or sec.section_type.title()} (Confidence: {sec.section_confidence:.2f})")
        lines.append(sec.content_md)
        lines.append("")

    if conflicts:
        lines.append("## Conflicts & Disputed Claims")
        for cf in conflicts:
            lines.append(f"- **[{cf.cause.upper()} | {cf.severity}]** {cf.explanation}")
        lines.append("")

    lines.append("## Source Reliability Appendix")
    for src in sources:
        lines.append(f"- [{src.title}]({src.url}) — `{src.domain}` ({src.source_type}, credibility: {src.credibility_score}/100)")
    return "\n".join(lines)


def export_json_bundle(
    run: ResearchRun,
    sections: list[ReportSection],
    claims: list[Claim],
    conflicts: list[Conflict],
    sources: list[Source],
) -> str:
    bundle: dict[str, Any] = {
        "run": {
            "id": str(run.id),
            "topic": run.topic,
            "status": run.status,
            "trust_score": run.trust_score,
        },
        "claims": [
            {"id": str(c.id), "text": c.text, "status": c.status, "confidence": c.confidence}
            for c in claims
        ],
        "conflicts": [
            {"id": str(cf.id), "cause": cf.cause, "explanation": cf.explanation, "severity": cf.severity}
            for cf in conflicts
        ],
        "sources": [
            {"id": str(s.id), "url": s.url, "domain": s.domain, "credibility_score": s.credibility_score}
            for s in sources
        ],
        "sections": [
            {"title": s.title, "type": s.section_type, "content_md": s.content_md}
            for s in sections
        ],
    }
    return json.dumps(bundle, indent=2)


def export_pdf_bytes(run: ResearchRun, sections: list[ReportSection]) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    y = 750
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, y, f"VERITAS Evidence Report: {run.topic[:60]}")
    y -= 24
    c.setFont("Helvetica", 10)
    c.drawString(50, y, f"Status: {run.status} | Trust Score: {run.trust_score or 0:.2f}")
    y -= 30
    for sec in sorted(sections, key=lambda s: s.order):
        if y < 100:
            c.showPage()
            y = 750
        c.setFont("Helvetica-Bold", 12)
        c.drawString(50, y, sec.title or sec.section_type.title())
        y -= 18
        c.setFont("Helvetica", 10)
        c.drawString(50, y, sec.content_md[:100])
        y -= 24
    c.save()
    return buf.getvalue()
