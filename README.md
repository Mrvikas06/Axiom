# VERITAS — Claim-Centric Multi-Agent Research & Fact-Checking Platform

VERITAS is a production-ready multi-agent research and verification system built for **PS03**. Instead of a "search + summarize" chatbot, VERITAS uses a shared **PostgreSQL + pgvector Evidence Graph** as the single source of truth. **No evidence, no sentence.**

## Architecture

```mermaid
flowchart TD
    U[User Topic] --> P[1. Planner Agent]
    P --> R1[2. Parallel Researchers]
    R1 --> E[3. Claim Extractor]
    E --> S[4. Credibility Scorer]
    S --> V[5. Verifier >=2 Origins]
    V --> C[6. Conflict Detector]
    C --> RC[7. Red-Team Critic Loop max 2]
    RC -->|Gap Found| R1
    RC -->|Approved| W[8. Synthesizer]
    W --> A[9. Citation Auditor]
    A --> DB[(PostgreSQL + pgvector Evidence Graph)]
    DB --> UI[Next.js 15: Mission Control / Evidence Board / Report View]
```

## Quick Start (One-Command Run)

```bash
cp .env.example .env
docker compose up --build
```

- **Frontend:** http://localhost:3000
- **Backend API:** http://localhost:8000/docs

## Demo Script (2-Minute Pitch Outline)
1. **0:00–0:25 — The Problem:** Most AI research tools hallucinate or hide disagreements. VERITAS makes the **Claim Ledger** the core.
2. **0:25–0:55 — Mission Control:** Open the seeded controversial topic *"Does intermittent fasting improve longevity?"* or launch a live run. Show the Planner splitting into sub-questions and parallel Researchers streaming SSE events.
3. **0:55–1:25 — Evidence Board:** Switch to the React Flow graph. Click a green (`verified`) claim to show ≥2 independent `origin_group_id` sources, and a red (`disputed`) claim to show the Conflict Detector's cause classification.
4. **1:25–2:00 — Report View & Citation Auditor:** Show the final report with section confidence meters, side-by-side Conflict cards, the Citation Auditor removing a hallucinated claim, and 1-click PDF/Markdown/JSON export.
