"""Database constraint, trigger, graph export, and cascade delete tests."""
import uuid
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError, InternalError
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.models import Claim, Evidence, ResearchRun, Source


@pytest.fixture
def db_session():
    engine = create_engine(settings.sync_database_url)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.rollback()
    session.close()


def test_verified_claim_requires_two_independent_origins(db_session):
    run = ResearchRun(topic="Test constraint topic", status="running")
    db_session.add(run)
    db_session.flush()

    src1 = Source(
        run_id=run.id,
        url="https://a.example.com/1",
        domain="a.example.com",
        title="Source A",
        source_type="news",
        content_hash="h1",
        clean_text="Quote A",
        origin_group_id="same-origin",
    )
    src2 = Source(
        run_id=run.id,
        url="https://b.example.com/2",
        domain="b.example.com",
        title="Source B",
        source_type="news",
        content_hash="h2",
        clean_text="Quote B",
        origin_group_id="same-origin",
    )
    db_session.add_all([src1, src2])
    db_session.flush()

    claim = Claim(run_id=run.id, text="Atomic claim", status="unverified")
    db_session.add(claim)
    db_session.flush()

    db_session.add_all(
        [
            Evidence(claim_id=claim.id, source_id=src1.id, quote="Quote A", stance="supports"),
            Evidence(claim_id=claim.id, source_id=src2.id, quote="Quote B", stance="supports"),
        ]
    )
    db_session.flush()

    # Should fail because both sources share origin_group_id='same-origin'
    claim.status = "verified"
    with pytest.raises(InternalError):
        db_session.flush()


def test_evidence_unique_constraint(db_session):
    run = ResearchRun(topic="Unique evidence test", status="running")
    db_session.add(run)
    db_session.flush()

    src = Source(
        run_id=run.id,
        url="https://u.example.com/1",
        domain="u.example.com",
        title="Source U",
        source_type="news",
        content_hash="hu",
        clean_text="Exact quote",
        origin_group_id="orig-u",
    )
    claim = Claim(run_id=run.id, text="Claim U", status="unverified")
    db_session.add_all([src, claim])
    db_session.flush()

    db_session.add(Evidence(claim_id=claim.id, source_id=src.id, quote="Exact quote"))
    db_session.flush()

    db_session.add(Evidence(claim_id=claim.id, source_id=src.id, quote="Exact quote"))
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_cascade_delete_on_run(db_session):
    run = ResearchRun(topic="Cascade delete test", status="running")
    db_session.add(run)
    db_session.flush()

    claim = Claim(run_id=run.id, text="Will be deleted", status="unverified")
    db_session.add(claim)
    db_session.flush()
    claim_id = claim.id

    db_session.delete(run)
    db_session.flush()

    remaining = db_session.execute(
        text("SELECT count(*) FROM claims WHERE id = :cid"), {"cid": claim_id}
    ).scalar_one()
    assert remaining == 0
