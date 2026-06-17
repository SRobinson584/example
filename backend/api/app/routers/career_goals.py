from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.access import get_manageable_employee, get_viewable_employee
from app.database import get_db

router = APIRouter(prefix="/employees/{employee_id}/career-goals", tags=["career-goals"])


def _get_owned_goal(db: Session, employee_id: int, goal_id: int) -> models.CareerGoal:
    goal = db.get(models.CareerGoal, goal_id)
    if not goal or goal.employee_id != employee_id:
        raise HTTPException(status_code=404, detail="Career goal not found")
    return goal


@router.get("", response_model=list[schemas.CareerGoalRead])
def list_goals(
    employee: models.Employee = Depends(get_viewable_employee), db: Session = Depends(get_db)
):
    stmt = select(models.CareerGoal).where(models.CareerGoal.employee_id == employee.id)
    return db.scalars(stmt).all()


@router.get("/{goal_id}", response_model=schemas.CareerGoalRead)
def get_goal(
    goal_id: int,
    employee: models.Employee = Depends(get_viewable_employee),
    db: Session = Depends(get_db),
):
    return _get_owned_goal(db, employee.id, goal_id)


@router.post("", response_model=schemas.CareerGoalRead, status_code=201)
def add_goal(
    payload: schemas.CareerGoalCreate,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    goal = models.CareerGoal(employee_id=employee.id, **payload.model_dump())
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return goal


@router.patch("/{goal_id}", response_model=schemas.CareerGoalRead)
def update_goal(
    goal_id: int,
    payload: schemas.CareerGoalUpdate,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    goal = _get_owned_goal(db, employee.id, goal_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(goal, field, value)
    db.commit()
    db.refresh(goal)
    return goal


@router.delete("/{goal_id}", status_code=204)
def delete_goal(
    goal_id: int,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    goal = _get_owned_goal(db, employee.id, goal_id)
    db.delete(goal)
    db.commit()
