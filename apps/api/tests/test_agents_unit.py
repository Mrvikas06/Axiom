import uuid
from app.agents.pipeline import CitationAuditorAgent, CredibilityScorerAgent, VerifierAgent
from app.models import Claim, Evidence, Source


def test_credibility_scorer_ranks_academic_above_blog():
    scorer = CredibilityScorerAgent()
    acad = scorer.score("academic", "nature.com")
    blog = scorer.score("blog", "random-blog.example.com")
    assert acad.score > blog.score
    assert acad.score >= 90


def test_verifier_enforces_two_independent_origins():
    verifier = VerifierAgent()
    claim = Claim(id=uuid.uuid4(), run_id=uuid.uuid4(), text="Test claim")
    s1 = Source(id=uuid.uuid4(), run_id=claim.run_id, url="https://a.com", domain="a.com", title="A", content_hash="1", clean_text="quote", origin_group_id="g1")
    s2 = Source(id=uuid.uuid4(), run_id=claim.run_id, url="https://b.com", domain="b.com", title="B", content_hash="2", clean_text="quote", origin_group_id="g1")
    ev1 = Evidence(claim_id=claim.id, source_id=s1.id, quote="quote", stance="supports")
    ev2 = Evidence(claim_id=claim.id, source_id=s2.id, quote="quote", stance="supports")

    # Same origin_group_id -> partial, not verified
    assert verifier.verify_claim(claim, [ev1, ev2], {s1.id: s1, s2.id: s2}) == "partial"

    # Different origin_group_id -> verified
    s2.origin_group_id = "g2"
    assert verifier.verify_claim(claim, [ev1, ev2], {s1.id: s1, s2.id: s2}) == "verified"


def test_citation_auditor_catches_hallucinated_quote():
    auditor = CitationAuditorAgent()
    s1 = Source(id=uuid.uuid4(), run_id=uuid.uuid4(), url="https://a.com", domain="a.com", title="A", content_hash="1", clean_text="Real clinical trial data.", origin_group_id="g1")
    ev_good = Evidence(claim_id=uuid.uuid4(), source_id=s1.id, quote="Real clinical trial data.", stance="supports")
    ev_bad = Evidence(claim_id=uuid.uuid4(), source_id=s1.id, quote="Fabricated 150 year lifespan.", stance="supports")

    trust = auditor.audit([ev_good, ev_bad], {s1.id: s1})
    assert ev_good.audit_passed is True
    assert ev_bad.audit_passed is False
    assert trust == 0.5
