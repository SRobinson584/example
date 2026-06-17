"""Populate the database with sample ACME Inc. data for local development.

Run with:  python seed.py

- Demo HR data (employees, reviews, competencies, training, dev plans) is
  seeded once (on an empty database).
- Login accounts are ensured every run (idempotent).

Demo login accounts (password for all: "password123"):
    hr@acmecorp.com           -> role: hr       (sees the whole org)
    alice.nguyen@acmecorp.com -> role: manager  (manages the Engineering team)
    bob.carter@acmecorp.com   -> role: employee (reports to Alice)
    carol.diaz@acmecorp.com   -> role: employee (reports to Alice)
    erin.park@acmecorp.com    -> role: employee (reports to Alice)
    sam.lee@acmecorp.com      -> role: employee (reports to Alice)
"""

from datetime import date

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app import models
from app.security import hash_password

DEMO_PASSWORD = "password123"


def seed_demo_data(db) -> None:
    eng = models.Department(name="Engineering")
    sales = models.Department(name="Sales")
    hr = models.Department(name="People & Culture")
    db.add_all([eng, sales, hr])
    db.flush()

    comm = models.Competency(name="Communication", category="Core")
    lead = models.Competency(name="Leadership", category="Core")
    py = models.Competency(name="Python", category="Technical")
    cloud = models.Competency(name="Cloud / AWS", category="Technical")
    db.add_all([comm, lead, py, cloud])
    db.flush()

    # Manager of the Engineering team.
    alice = models.Employee(
        first_name="Alice", last_name="Nguyen", email="alice.nguyen@acmecorp.com",
        job_title="Engineering Manager", hire_date=date(2019, 3, 11), department=eng,
    )
    db.add(alice)
    db.flush()

    # Alice's direct reports — every demo employee links to her so the manager
    # dashboard shows a populated team.
    bob = models.Employee(
        first_name="Bob", last_name="Carter", email="bob.carter@acmecorp.com",
        job_title="Senior Software Engineer", hire_date=date(2021, 7, 1),
        department=eng, manager=alice,
    )
    carol = models.Employee(
        first_name="Carol", last_name="Diaz", email="carol.diaz@acmecorp.com",
        job_title="Software Engineer", hire_date=date(2023, 1, 16),
        department=eng, manager=alice,
    )
    erin = models.Employee(
        first_name="Erin", last_name="Park", email="erin.park@acmecorp.com",
        job_title="Software Engineer", hire_date=date(2023, 8, 21),
        department=eng, manager=alice,
    )
    sam = models.Employee(
        first_name="Sam", last_name="Lee", email="sam.lee@acmecorp.com",
        job_title="Junior Software Engineer", hire_date=date(2024, 6, 3),
        department=eng, manager=alice,
    )
    # A non-team employee in another department (HR-only visibility in the org view).
    dan = models.Employee(
        first_name="Dan", last_name="Okafor", email="dan.okafor@acmecorp.com",
        job_title="Account Executive", hire_date=date(2022, 9, 5), department=sales,
    )
    db.add_all([bob, carol, erin, sam, dan])
    db.flush()

    db.add_all([
        models.PerformanceReview(employee=bob, review_period="2025-H1", rating=5,
            summary="Exceeds expectations; led the billing migration.",
            reviewer="Alice Nguyen", reviewed_on=date(2025, 6, 30)),
        models.PerformanceReview(employee=bob, review_period="2024-H2", rating=4,
            summary="Strong delivery, growing into a lead role.",
            reviewer="Alice Nguyen", reviewed_on=date(2024, 12, 20)),
        models.PerformanceReview(employee=carol, review_period="2025-H1", rating=3,
            summary="Solid contributor; needs depth in cloud infra.",
            reviewer="Alice Nguyen", reviewed_on=date(2025, 6, 30)),
        models.PerformanceReview(employee=erin, review_period="2025-H1", rating=4,
            summary="Reliable delivery; ready for more ownership.",
            reviewer="Alice Nguyen", reviewed_on=date(2025, 6, 30)),
        models.PerformanceReview(employee=sam, review_period="2025-H1", rating=3,
            summary="Promising start; ramping up on the codebase.",
            reviewer="Alice Nguyen", reviewed_on=date(2025, 6, 30)),
        models.PerformanceReview(employee=dan, review_period="2025-H1", rating=4,
            summary="Beat quota by 12%.", reviewer="Sales Director",
            reviewed_on=date(2025, 6, 28)),
    ])

    db.add_all([
        models.EmployeeCompetency(employee=bob, competency=py, current_level=5, required_level=4),
        models.EmployeeCompetency(employee=bob, competency=cloud, current_level=3, required_level=4),
        models.EmployeeCompetency(employee=carol, competency=py, current_level=3, required_level=4),
        models.EmployeeCompetency(employee=carol, competency=cloud, current_level=2, required_level=4),
        models.EmployeeCompetency(employee=erin, competency=py, current_level=4, required_level=4),
        models.EmployeeCompetency(employee=erin, competency=comm, current_level=3, required_level=4),
        models.EmployeeCompetency(employee=sam, competency=py, current_level=2, required_level=3),
        models.EmployeeCompetency(employee=dan, competency=comm, current_level=4, required_level=4),
    ])

    db.add_all([
        models.TrainingRecord(employee=carol, title="AWS Cloud Practitioner",
            provider="AWS Training", status="in_progress"),
        models.TrainingRecord(employee=bob, title="Tech Lead Fundamentals",
            provider="Internal Academy", status="completed", completed_on=date(2025, 2, 14)),
        models.TrainingRecord(employee=sam, title="Onboarding Bootcamp",
            provider="Internal Academy", status="completed", completed_on=date(2024, 7, 1)),
        models.TrainingRecord(employee=erin, title="Effective Communication",
            provider="Internal Academy", status="planned"),
    ])

    db.add_all([
        models.DevelopmentPlan(employee=carol, title="Grow cloud infrastructure depth",
            description="Reach required AWS level via training + a migration project.",
            status="in_progress", target_date=date(2025, 12, 31)),
        models.DevelopmentPlan(employee=bob, title="Prepare for Tech Lead role",
            description="Mentor two engineers and own a cross-team initiative.",
            status="planned", target_date=date(2026, 6, 30)),
        models.DevelopmentPlan(employee=sam, title="Reach mid-level proficiency",
            description="Complete core Python track and ship two features solo.",
            status="in_progress", target_date=date(2026, 3, 31)),
    ])

    db.add_all([
        models.CareerGoal(employee=bob, title="Become a Tech Lead",
            description="Step into a lead role within the next year.",
            status="active", target_date=date(2026, 6, 30)),
        models.CareerGoal(employee=carol, title="Specialise in cloud architecture",
            description="Grow into a cloud-focused senior engineer.",
            status="active", target_date=date(2026, 12, 31)),
        models.CareerGoal(employee=sam, title="Reach Software Engineer II",
            description="Promote out of the junior band.",
            status="active", target_date=date(2026, 9, 30)),
    ])

    db.commit()
    print("Seeded sample ACME data: 3 departments, 6 employees, reviews, competencies, training, dev plans.")


def _employee_id_by_email(db, email: str) -> int | None:
    emp = db.scalar(select(models.Employee).where(models.Employee.email == email))
    return emp.id if emp else None


def ensure_users(db) -> None:
    """Create demo login accounts if they don't already exist (idempotent).

    1 HR, 1 manager, 4 employees — every employee account links to an employee
    record that reports to the manager (Alice)."""
    accounts = [
        ("hr@acmecorp.com", "hr", None),
        ("alice.nguyen@acmecorp.com", "manager", "alice.nguyen@acmecorp.com"),
        ("bob.carter@acmecorp.com", "employee", "bob.carter@acmecorp.com"),
        ("carol.diaz@acmecorp.com", "employee", "carol.diaz@acmecorp.com"),
        ("erin.park@acmecorp.com", "employee", "erin.park@acmecorp.com"),
        ("sam.lee@acmecorp.com", "employee", "sam.lee@acmecorp.com"),
    ]
    created = 0
    for email, role, link_email in accounts:
        if db.scalar(select(models.User).where(models.User.email == email)):
            continue
        db.add(models.User(
            email=email,
            password_hash=hash_password(DEMO_PASSWORD),
            role=role,
            employee_id=_employee_id_by_email(db, link_email) if link_email else None,
        ))
        created += 1
    db.commit()
    if created:
        print(f"Created {created} demo login account(s). Password: '{DEMO_PASSWORD}'.")
    else:
        print("Demo login accounts already present.")


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(models.Employee).count() == 0:
            seed_demo_data(db)
        else:
            print("Demo data already present; skipping employee seed.")
        ensure_users(db)
    finally:
        db.close()


if __name__ == "__main__":
    seed()
