from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.access import get_manageable_employee, get_viewable_employee, visible_employee_ids
from app.database import get_db
from app.security import get_current_user, require_roles

# Every route requires a valid token. Visibility/edit scoping is enforced per
# route via the access-control dependencies and helpers.
router = APIRouter(
    prefix="/employees",
    tags=["employees"],
    dependencies=[Depends(get_current_user)],
)

hr_only = require_roles("hr")


# ---------- Employee profiles ----------
@router.get("", response_model=list[schemas.EmployeeRead])
def list_employees(
    q: str | None = Query(None, description="Search name, email, or job title"),
    department_id: int | None = None,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    stmt = select(models.Employee)

    # Scope the result set to what this user may see.
    ids = visible_employee_ids(db, user)
    if ids is not None:
        if not ids:
            return []
        stmt = stmt.where(models.Employee.id.in_(ids))

    if department_id is not None:
        stmt = stmt.where(models.Employee.department_id == department_id)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(
            (models.Employee.first_name.ilike(like))
            | (models.Employee.last_name.ilike(like))
            | (models.Employee.email.ilike(like))
            | (models.Employee.job_title.ilike(like))
        )
    return db.scalars(stmt.order_by(models.Employee.last_name)).all()


@router.get("/{employee_id}", response_model=schemas.EmployeeRead)
def get_employee(employee: models.Employee = Depends(get_viewable_employee)):
    return employee


def _validate_refs(db: Session, department_id: int | None, manager_id: int | None) -> None:
    """Reject unknown department/manager ids with a 404 instead of letting the
    database raise an integrity error (which would surface as a 500)."""
    if department_id is not None and not db.get(models.Department, department_id):
        raise HTTPException(status_code=404, detail="Department not found")
    if manager_id is not None and not db.get(models.Employee, manager_id):
        raise HTTPException(status_code=404, detail="Manager not found")


@router.post("", response_model=schemas.EmployeeRead, status_code=201, dependencies=[Depends(hr_only)])
def create_employee(payload: schemas.EmployeeCreate, db: Session = Depends(get_db)):
    if db.scalar(select(models.Employee).where(models.Employee.email == payload.email)):
        raise HTTPException(status_code=409, detail="Email already exists")
    _validate_refs(db, payload.department_id, payload.manager_id)
    employee = models.Employee(**payload.model_dump())
    db.add(employee)
    db.commit()
    db.refresh(employee)
    return employee


@router.patch("/{employee_id}", response_model=schemas.EmployeeRead, dependencies=[Depends(hr_only)])
def update_employee(
    employee_id: int, payload: schemas.EmployeeUpdate, db: Session = Depends(get_db)
):
    employee = db.get(models.Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    data = payload.model_dump(exclude_unset=True)
    _validate_refs(db, data.get("department_id"), data.get("manager_id"))
    for field, value in data.items():
        setattr(employee, field, value)
    db.commit()
    db.refresh(employee)
    return employee


@router.delete("/{employee_id}", status_code=204, dependencies=[Depends(hr_only)])
def delete_employee(employee_id: int, db: Session = Depends(get_db)):
    employee = db.get(models.Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    db.delete(employee)
    db.commit()


# ---------- Performance reviews (nested) ----------
@router.get("/{employee_id}/reviews", response_model=list[schemas.PerformanceReviewRead])
def list_employee_reviews(
    employee: models.Employee = Depends(get_viewable_employee), db: Session = Depends(get_db)
):
    stmt = (
        select(models.PerformanceReview)
        .where(models.PerformanceReview.employee_id == employee.id)
        .order_by(models.PerformanceReview.reviewed_on.desc())
    )
    return db.scalars(stmt).all()


@router.get(
    "/{employee_id}/reviews/{review_id}", response_model=schemas.PerformanceReviewRead
)
def get_employee_review(
    review_id: int,
    employee: models.Employee = Depends(get_viewable_employee),
    db: Session = Depends(get_db),
):
    review = db.get(models.PerformanceReview, review_id)
    if not review or review.employee_id != employee.id:
        raise HTTPException(status_code=404, detail="Review not found")
    return review


@router.post(
    "/{employee_id}/reviews", response_model=schemas.PerformanceReviewRead, status_code=201
)
def add_employee_review(
    payload: schemas.PerformanceReviewCreate,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    review = models.PerformanceReview(employee_id=employee.id, **payload.model_dump())
    db.add(review)
    db.commit()
    db.refresh(review)
    return review


@router.patch(
    "/{employee_id}/reviews/{review_id}", response_model=schemas.PerformanceReviewRead
)
def update_employee_review(
    review_id: int,
    payload: schemas.PerformanceReviewUpdate,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    review = db.get(models.PerformanceReview, review_id)
    if not review or review.employee_id != employee.id:
        raise HTTPException(status_code=404, detail="Review not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(review, field, value)
    db.commit()
    db.refresh(review)
    return review


@router.delete("/{employee_id}/reviews/{review_id}", status_code=204)
def delete_employee_review(
    review_id: int,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    review = db.get(models.PerformanceReview, review_id)
    if not review or review.employee_id != employee.id:
        raise HTTPException(status_code=404, detail="Review not found")
    db.delete(review)
    db.commit()
