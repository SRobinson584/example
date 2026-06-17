from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.access import get_manageable_employee, get_viewable_employee
from app.database import get_db

router = APIRouter(
    prefix="/employees/{employee_id}/development-plans", tags=["development-plans"]
)


@router.get("", response_model=list[schemas.DevelopmentPlanRead])
def list_plans(
    employee: models.Employee = Depends(get_viewable_employee), db: Session = Depends(get_db)
):
    stmt = select(models.DevelopmentPlan).where(
        models.DevelopmentPlan.employee_id == employee.id
    )
    return db.scalars(stmt).all()


@router.get("/{plan_id}", response_model=schemas.DevelopmentPlanRead)
def get_plan(
    plan_id: int,
    employee: models.Employee = Depends(get_viewable_employee),
    db: Session = Depends(get_db),
):
    plan = db.get(models.DevelopmentPlan, plan_id)
    if not plan or plan.employee_id != employee.id:
        raise HTTPException(status_code=404, detail="Development plan not found")
    return plan


@router.post("", response_model=schemas.DevelopmentPlanRead, status_code=201)
def add_plan(
    payload: schemas.DevelopmentPlanCreate,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    plan = models.DevelopmentPlan(employee_id=employee.id, **payload.model_dump())
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan


@router.patch("/{plan_id}", response_model=schemas.DevelopmentPlanRead)
def update_plan(
    plan_id: int,
    payload: schemas.DevelopmentPlanUpdate,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    plan = db.get(models.DevelopmentPlan, plan_id)
    if not plan or plan.employee_id != employee.id:
        raise HTTPException(status_code=404, detail="Development plan not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(plan, field, value)
    db.commit()
    db.refresh(plan)
    return plan


@router.delete("/{plan_id}", status_code=204)
def delete_plan(
    plan_id: int,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    plan = db.get(models.DevelopmentPlan, plan_id)
    if not plan or plan.employee_id != employee.id:
        raise HTTPException(status_code=404, detail="Development plan not found")
    db.delete(plan)
    db.commit()
