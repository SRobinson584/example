"""Object-level role-based access control.

Rules:
- hr       : view and manage ALL employees and their records.
- manager  : view self + direct reports; manage records for direct reports.
- employee : view only their own profile and records; manage nothing.

A "managed record" is a review, development plan, competency, or training row
belonging to an employee. Editing the employee profile itself is HR-only.
"""

from fastapi import Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models
from app.database import get_db
from app.security import get_current_user


def _report_ids(db: Session, manager_employee_id: int) -> set[int]:
    rows = db.scalars(
        select(models.Employee.id).where(models.Employee.manager_id == manager_employee_id)
    ).all()
    return set(rows)


def visible_employee_ids(db: Session, user: models.User) -> set[int] | None:
    """Employee ids the user may VIEW. None means 'all' (HR)."""
    if user.role == "hr":
        return None
    if user.employee_id is None:
        return set()
    if user.role == "manager":
        return {user.employee_id, *_report_ids(db, user.employee_id)}
    return {user.employee_id}  # employee → self only


def manageable_employee_ids(db: Session, user: models.User) -> set[int] | None:
    """Employee ids whose records the user may EDIT. None means 'all' (HR)."""
    if user.role == "hr":
        return None
    if user.role == "manager" and user.employee_id is not None:
        return _report_ids(db, user.employee_id)  # team only
    return set()  # employees manage nothing


def can_view(db: Session, user: models.User, employee_id: int) -> bool:
    ids = visible_employee_ids(db, user)
    return ids is None or employee_id in ids


def can_manage(db: Session, user: models.User, employee_id: int) -> bool:
    ids = manageable_employee_ids(db, user)
    return ids is None or employee_id in ids


# ---- FastAPI dependencies that resolve + authorize the employee in the path ----
def get_viewable_employee(
    employee_id: int = Path(...),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
) -> models.Employee:
    employee = db.get(models.Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    if not can_view(db, user, employee_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not allowed to view this employee",
        )
    return employee


def get_manageable_employee(
    employee_id: int = Path(...),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
) -> models.Employee:
    employee = db.get(models.Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    if not can_manage(db, user, employee_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not allowed to edit this employee's records",
        )
    return employee
