from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.models import Claim, ClaimEvent
from app.models.enums import ClaimStatus
from app.services import state_machine
from app.services.state_machine import TRANSITIONS, InvalidTransition, transition

ROLES = ("customer", "adjuster", "system")


def make_claim(db, seeded, status: str) -> Claim:
    claim = Claim(
        claim_number=f"CLM-T-{status}",
        policy_id=seeded["policies"]["CC-MC-100001"],
        user_id=seeded["users"]["priya@demo.in"],
        type="ACCIDENT",
        cause="COLLISION",
        status=status,
        incident_date=date(2026, 1, 1),
    )
    db.add(claim)
    db.flush()
    return claim


def test_table_matches_the_specification():
    assert {(str(a), str(b)): role for (a, b), role in TRANSITIONS.items()} == {
        ("DRAFT", "SUBMITTED"): "customer",
        ("SUBMITTED", "AI_PROCESSING"): "system",
        ("AI_PROCESSING", "AUTO_APPROVED"): "system",
        ("AI_PROCESSING", "NEEDS_INFO"): "system",
        ("AI_PROCESSING", "UNDER_REVIEW"): "system",
        ("NEEDS_INFO", "SUBMITTED"): "customer",
        ("UNDER_REVIEW", "APPROVED"): "adjuster",
        ("UNDER_REVIEW", "PARTIALLY_APPROVED"): "adjuster",
        ("UNDER_REVIEW", "NEEDS_INFO"): "adjuster",
        ("UNDER_REVIEW", "REJECTED"): "adjuster",
        ("APPROVED", "SETTLED"): "adjuster",
        ("PARTIALLY_APPROVED", "SETTLED"): "adjuster",
        ("AUTO_APPROVED", "SETTLED"): "adjuster",
    }


@pytest.mark.parametrize(("source", "target"), list(TRANSITIONS))
def test_allowed_transitions_append_an_event(db, seeded, source, target):
    claim = make_claim(db, seeded, source)

    transition(db, claim, target, role=TRANSITIONS[(source, target)], note="ok")
    db.commit()

    event = db.scalars(select(ClaimEvent).where(ClaimEvent.claim_id == claim.id)).one()
    assert (event.from_status, event.to_status, event.note) == (source, target, "ok")
    assert claim.status == target


def test_every_other_transition_is_rejected(db, seeded):
    claim = make_claim(db, seeded, "DRAFT")
    for source in ClaimStatus:
        for target in ClaimStatus:
            for role in ROLES:
                if TRANSITIONS.get((source, target)) == role:
                    continue
                claim.status = source
                with pytest.raises(InvalidTransition) as error:
                    transition(db, claim, target, role=role)
                assert error.value.status_code == 409
    assert db.scalars(select(ClaimEvent)).all() == []


@pytest.mark.parametrize(
    ("source", "target", "hours"),
    [("AI_PROCESSING", "UNDER_REVIEW", 48), ("AI_PROCESSING", "NEEDS_INFO", 168)],
)
def test_sla_is_set(db, seeded, source, target, hours):
    claim = make_claim(db, seeded, source)
    event = transition(db, claim, target, role="system")
    assert claim.sla_due_at - event.created_at == timedelta(hours=hours)


def test_sla_is_cleared_on_decision(db, seeded):
    claim = make_claim(db, seeded, "AI_PROCESSING")
    transition(db, claim, "UNDER_REVIEW", role="system")
    transition(db, claim, "APPROVED", role="adjuster")
    assert claim.sla_due_at is None


def test_events_are_append_only(db, seeded):
    claim = make_claim(db, seeded, "DRAFT")
    state_machine.record_creation(db, claim, claim.user_id)
    db.commit()
    event = db.scalars(select(ClaimEvent)).one()

    event.note = "rewritten"
    with pytest.raises(RuntimeError):
        db.commit()
    db.rollback()
    db.delete(event)
    with pytest.raises(RuntimeError):
        db.commit()
