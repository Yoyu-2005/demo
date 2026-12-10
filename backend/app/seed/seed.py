"""Idempotent demo data: `python -m app.seed.seed`."""

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Policy, User
from app.repositories import users as user_repo
from app.seed import sample_docs
from app.seed.claims import seed_claims
from app.services.rules_engine.depreciation import add_months

DEMO_PASSWORD = "Demo@1234"  # public demo credentials, listed in AGENTS.md §16

USERS = [
    ("Priya Sharma", "priya@demo.in", "customer"),
    ("Rahul Deshmukh", "rahul@demo.in", "customer"),
    ("Ananya Iyer", "ananya@demo.in", "customer"),
    ("Vikram Patil", "vikram@demo.in", "customer"),
    ("Sneha Kulkarni", "sneha@demo.in", "customer"),
    ("Arjun Mehta", "arjun@demo.in", "adjuster"),
    ("Kavita Rao", "kavita@demo.in", "adjuster"),
]

# number, owner, registration, car, vehicle age (months), IDV ₹, add-ons, policy started (days ago)
POLICIES = [
    ("CC-MC-100001", "priya@demo.in", "KA01AB1234", "Hyundai Creta", 32, 600_000, [], 250),
    ("CC-MC-100002", "priya@demo.in", "KA05MN4321", "Maruti Baleno", 14, 550_000, ["ZERO_DEP"], 190),
    ("CC-MC-100003", "rahul@demo.in", "MH12CD5678", "Tata Nexon", 20, 850_000, [], 300),
    ("CC-MC-100004", "rahul@demo.in", "MH14EF2468", "Honda City", 55, 600_000, [], 120),
    ("CC-MC-100005", "ananya@demo.in", "KA03GH1357", "Kia Seltos", 9, 1_200_000, ["ZERO_DEP"], 270),
    ("CC-MC-100006", "vikram@demo.in", "MH02JK9753", "Mahindra XUV700", 26, 1_150_000, [], 220),
    ("CC-MC-100007", "vikram@demo.in", "KA51PQ8642", "Maruti Swift", 70, 400_000, [], 340),
    ("CC-MC-100008", "sneha@demo.in", "KA19RS7531", "Toyota Innova Crysta", 40, 1_100_000, [], 150),
]


def seed_users(db: Session) -> dict[str, User]:
    password_hash = hash_password(DEMO_PASSWORD)
    result = {}
    for name, email, role in USERS:
        user = user_repo.get_by_email(db, email)
        if user is None:
            user = User(name=name, email=email, role=role, password_hash=password_hash)
            db.add(user)
        result[email] = user
    db.flush()
    return result


def seed_policies(db: Session, users: dict[str, User], today: date) -> dict[str, Policy]:
    result = {}
    for number, email, reg, model, age_months, idv_rupees, addons, started_days_ago in POLICIES:
        policy = db.scalar(select(Policy).where(Policy.policy_number == number))
        if policy is None:
            start = today - timedelta(days=started_days_ago)
            policy = Policy(
                policy_number=number,
                user_id=users[email].id,
                vehicle_reg=reg,
                make_model=model,
                # A few days past the whole month, so the age bracket holds for recent incidents.
                manufacture_date=add_months(today, -age_months) - timedelta(days=10),
                idv_paise=idv_rupees * 100,
                deductible_paise=200_000,
                addons=addons,
                start_date=start,
                end_date=start + timedelta(days=364),
            )
            db.add(policy)
        result[number] = policy
    db.flush()
    return result


def seed(db: Session) -> int:
    """Create whatever demo data is missing and return the number of claims added."""
    users = seed_users(db)
    policies = seed_policies(db, users, clock.today())
    db.commit()
    return seed_claims(db, users, policies)


def main() -> None:
    folder = sample_docs.generate()
    with SessionLocal() as db:
        added = seed(db)
    print(f"Users: {len(USERS)}, policies: {len(POLICIES)}, new claims: {added}. Password: {DEMO_PASSWORD}")
    print(f"Sample documents for the live demo: {folder.resolve()}")


if __name__ == "__main__":
    main()
