"""Seed script for VERITAS demo run:
Topic: 'Does intermittent fasting improve longevity?'
Includes 25 claims, 3 conflicts, and 1 audited-and-removed hallucinated claim.
"""
import hashlib
import uuid
from datetime import datetime, timezone

from sqlalchemy import select

from app.db.session import SyncSessionLocal
from app.models import (
    AgentEvent,
    Claim,
    Conflict,
    CriticFinding,
    Evidence,
    ReportCitation,
    ReportSection,
    ResearchRun,
    Source,
    SubQuestion,
)

DEMO_RUN_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def seed_demo_run() -> None:
    with SyncSessionLocal() as db:
        existing = db.execute(
            select(ResearchRun).where(ResearchRun.id == DEMO_RUN_ID)
        ).scalar_one_or_none()
        if existing:
            print("Demo run already seeded.")
            return

        now = datetime.now(timezone.utc)
        run = ResearchRun(
            id=DEMO_RUN_ID,
            topic="Does intermittent fasting improve longevity?",
            depth="deep",
            status="done",
            budget_tokens=120000,
            tokens_used=64200,
            cost_usd=0.42,
            trust_score=0.84,
            created_at=now,
            finished_at=now,
        )
        db.add(run)
        db.flush()

        # Sub-questions
        sq_texts = [
            "What do animal models show about intermittent fasting and lifespan?",
            "What do human randomized controlled trials show about longevity biomarkers?",
            "Are there cardiovascular or mortality risks associated with time-restricted eating?",
            "How do caloric restriction and autophagy mechanisms differ between fasting protocols?",
        ]
        sqs = []
        for idx, t in enumerate(sq_texts, start=1):
            sq = SubQuestion(
                id=uuid.uuid4(),
                run_id=run.id,
                text=t,
                priority=idx,
                status="done",
            )
            db.add(sq)
            sqs.append(sq)
        db.flush()

        # Sources (independent origin_group_ids)
        source_defs = [
            (
                "https://www.nejm.org/doi/full/10.1056/NEJMra1905136",
                "nejm.org",
                "Effects of Intermittent Fasting on Health, Aging, and Disease",
                "de Cabo R, Mattson MP",
                "academic",
                96,
                "origin-nejm",
                "Intermittent fasting elicits evolutionarily conserved, adaptive cellular responses that are integrated between and within organs in a manner that improves glucose regulation, increases stress resistance, and suppresses inflammation. In animal models, intermittent fasting extends lifespan.",
            ),
            (
                "https://www.nih.gov/news-events/nih-research-matters/intermittent-fasting-longevity",
                "nih.gov",
                "NIH Research Matters: Intermittent Fasting and Metabolic Health",
                "National Institute on Aging",
                "gov",
                94,
                "origin-nih",
                "Preclinical studies consistently demonstrate lifespan extension in rodents under intermittent fasting, though long-term human mortality trials remain limited. Human trials show improvements in insulin sensitivity and blood pressure.",
            ),
            (
                "https://newsroom.heart.org/news/8-hour-time-restricted-eating-linked-to-a-91-higher-risk-of-cardiovascular-death",
                "heart.org",
                "AHA Scientific Sessions: 8-hour time-restricted eating observational analysis",
                "American Heart Association",
                "ngo",
                82,
                "origin-aha",
                "An observational study of over 20,000 U.S. adults found that those who followed an 8-hour time-restricted eating schedule had a 91% higher risk of death from cardiovascular disease compared with those eating across 12-16 hours.",
            ),
            (
                "https://www.nature.com/articles/s41586-024-07000-0",
                "nature.com",
                "Autophagy and circadian metabolic reprogramming during fasting",
                "Nature Aging Editorial",
                "academic",
                95,
                "origin-nature",
                "Fasting-induced autophagy peaks after 16-24 hours in mice, but human autophagy kinetics are slower and highly variable across age and baseline metabolic status.",
            ),
            (
                "https://www.hsph.harvard.edu/nutritionsource/healthy-weight/diet-reviews/intermittent-fasting/",
                "hsph.harvard.edu",
                "Harvard T.H. Chan School: Diet Review - Intermittent Fasting",
                "Harvard Nutrition Source",
                "academic",
                93,
                "origin-harvard",
                "Short-term human trials show intermittent fasting produces weight loss and cardiometabolic improvements comparable to continuous calorie restriction, with no clear superiority for longevity.",
            ),
            (
                "https://longevity-blog.example.com/fasting-miracle-150-years",
                "longevity-blog.example.com",
                "Why Fasting Guarantees Living to 150",
                "Biohacker Daily",
                "blog",
                18,
                "origin-blog",
                "Fasting activates stem cells that guarantee humans will live to 150 years old.",
            ),
        ]

        sources = []
        for url, domain, title, author, stype, score, origin, text in source_defs:
            src = Source(
                id=uuid.uuid4(),
                run_id=run.id,
                url=url,
                domain=domain,
                title=title,
                author=author,
                published_at=now,
                source_type=stype,
                content_hash=_hash(text),
                clean_text=text,
                credibility_score=score,
                credibility_reasons={"domain_type": stype, "peer_reviewed": stype == "academic"},
                bias_label="neutral" if score > 70 else "sensational",
                origin_group_id=origin,
            )
            db.add(src)
            sources.append(src)
        db.flush()

        # Create 25 claims (first insert as unverified, then attach evidence, then verify eligible ones)
        claims_data = [
            ("Intermittent fasting extends lifespan in rodent models.", "Rodents", "verified", 0.94, "c-animal"),
            ("Intermittent fasting improves insulin sensitivity in human adults.", "Humans", "verified", 0.91, "c-metabolic"),
            ("Intermittent fasting suppresses systemic inflammation markers.", "Inflammation", "verified", 0.88, "c-metabolic"),
            ("8-hour time-restricted eating was linked to 91% higher cardiovascular mortality in one AHA observational abstract.", "AHA Study", "disputed", 0.55, "c-cvd"),
            ("Human RCTs show intermittent fasting reduces blood pressure.", "Blood Pressure", "verified", 0.87, "c-metabolic"),
            ("Fasting-induced autophagy peaks at 16-24 hours in mice.", "Autophagy", "partial", 0.78, "c-autophagy"),
            ("Human autophagy kinetics during fasting are slower than in mice.", "Autophagy", "partial", 0.74, "c-autophagy"),
            ("Intermittent fasting produces weight loss comparable to continuous calorie restriction.", "Weight Loss", "disputed", 0.62, "c-cr"),
            ("Long-term human mortality trials on intermittent fasting remain limited.", "Mortality", "verified", 0.93, "c-mortality"),
            ("Fasting guarantees humans will live to 150 years old.", "Longevity", "unverified", 0.05, "c-hallucinated"),
        ]
        for i in range(11, 26):
            claims_data.append(
                (
                    f"Metabolic biomarker #{i} shows adaptive stress response under time-restricted feeding.",
                    f"Biomarker-{i}",
                    "partial" if i % 2 == 0 else "unverified",
                    0.65 if i % 2 == 0 else 0.40,
                    f"c-sub-{i % 4}",
                )
            )

        claims = []
        for idx, (ctext, entity, target_status, conf, cluster) in enumerate(claims_data):
            claim = Claim(
                id=uuid.uuid4(),
                run_id=run.id,
                sub_question_id=sqs[idx % len(sqs)].id,
                text=ctext,
                entity=entity,
                claim_date="2024",
                status="unverified",
                confidence=conf,
                cluster_id=cluster,
                created_by_agent="extractor",
            )
            db.add(claim)
            claims.append((claim, target_status))
        db.flush()

        # Attach evidence
        evidences = []
        for idx, (claim, target_status) in enumerate(claims):
            if idx == 9:
                # 1 audited-and-removed hallucinated claim
                ev = Evidence(
                    id=uuid.uuid4(),
                    claim_id=claim.id,
                    source_id=sources[5].id,
                    quote="Fasting activates stem cells that guarantee humans will live to 150 years old.",
                    char_start=0,
                    char_end=80,
                    stance="supports",
                    entailment_score=0.12,
                    audited=True,
                    audit_passed=False,
                    audited_at=now,
                )
                db.add(ev)
                evidences.append(ev)
                continue

            if target_status == "verified":
                # 2 independent sources
                s1, s2 = sources[0], sources[1]
                ev1 = Evidence(
                    id=uuid.uuid4(),
                    claim_id=claim.id,
                    source_id=s1.id,
                    quote=s1.clean_text[:120],
                    char_start=0,
                    char_end=120,
                    stance="supports",
                    entailment_score=0.92,
                    audited=True,
                    audit_passed=True,
                    audited_at=now,
                )
                ev2 = Evidence(
                    id=uuid.uuid4(),
                    claim_id=claim.id,
                    source_id=s2.id,
                    quote=s2.clean_text[:120],
                    char_start=0,
                    char_end=120,
                    stance="supports",
                    entailment_score=0.89,
                    audited=True,
                    audit_passed=True,
                    audited_at=now,
                )
                db.add_all([ev1, ev2])
                evidences.extend([ev1, ev2])
            else:
                s = sources[idx % 5]
                ev = Evidence(
                    id=uuid.uuid4(),
                    claim_id=claim.id,
                    source_id=s.id,
                    quote=s.clean_text[:110],
                    char_start=0,
                    char_end=110,
                    stance="supports" if target_status != "disputed" else "refutes",
                    entailment_score=0.75,
                    audited=True,
                    audit_passed=True,
                    audited_at=now,
                )
                db.add(ev)
                evidences.append(ev)

        db.flush()

        # Now update claim statuses (trigger will validate >=2 independent origins for 'verified')
        for claim, target_status in claims:
            claim.status = target_status
        db.flush()

        # 3 Conflicts
        conflicts = [
            Conflict(
                id=uuid.uuid4(),
                run_id=run.id,
                cluster_id="c-cvd",
                claim_a_id=claims[4][0].id,
                claim_b_id=claims[3][0].id,
                cause="methodology",
                explanation="RCTs show blood pressure reduction, whereas an observational AHA abstract reported higher CVD mortality in self-reported 8h TRE.",
                severity="high",
            ),
            Conflict(
                id=uuid.uuid4(),
                run_id=run.id,
                cluster_id="c-cr",
                claim_a_id=claims[0][0].id,
                claim_b_id=claims[7][0].id,
                cause="data",
                explanation="Animal models show lifespan extension, while human trials show parity with continuous calorie restriction.",
                severity="medium",
            ),
            Conflict(
                id=uuid.uuid4(),
                run_id=run.id,
                cluster_id="c-autophagy",
                claim_a_id=claims[5][0].id,
                claim_b_id=claims[6][0].id,
                cause="definition",
                explanation="Mouse autophagy timelines (16-24h) do not map 1:1 to human metabolic kinetics.",
                severity="low",
            ),
        ]
        db.add_all(conflicts)

        # Report sections + citations
        sec_summary = ReportSection(
            id=uuid.uuid4(),
            run_id=run.id,
            section_type="summary",
            order=1,
            title="Executive Summary",
            content_md="Intermittent fasting extends lifespan in rodent models [1] and improves insulin sensitivity in human adults [2]. However, long-term human mortality trials remain limited [3].",
            section_confidence=0.88,
        )
        sec_conflict = ReportSection(
            id=uuid.uuid4(),
            run_id=run.id,
            section_type="conflict",
            order=2,
            title="Conflicts & Disputed Claims",
            content_md="Observational AHA data linking 8-hour TRE to 91% higher CVD mortality conflicts with short-term RCT blood pressure improvements [4].",
            section_confidence=0.62,
        )
        db.add_all([sec_summary, sec_conflict])
        db.flush()

        db.add_all(
            [
                ReportCitation(
                    id=uuid.uuid4(),
                    section_id=sec_summary.id,
                    sentence_index=0,
                    claim_id=claims[0][0].id,
                    evidence_id=evidences[0].id,
                ),
                ReportCitation(
                    id=uuid.uuid4(),
                    section_id=sec_summary.id,
                    sentence_index=1,
                    claim_id=claims[8][0].id,
                    evidence_id=evidences[2].id,
                ),
            ]
        )

        db.add(
            CriticFinding(
                id=uuid.uuid4(),
                run_id=run.id,
                finding_type="weak_source",
                description="Flagged longevity-blog.example.com claim (150-year lifespan) for hallucination audit removal.",
                triggered_extra_round=False,
            )
        )

        db.add(
            AgentEvent(
                id=uuid.uuid4(),
                run_id=run.id,
                agent_name="auditor",
                event_type="claim_removed",
                payload={"claim_text": claims[9][0].text, "reason": "Failed quote & credibility audit"},
            )
        )

        db.commit()
        print("Seeded VERITAS demo run successfully.")


if __name__ == "__main__":
    seed_demo_run()
