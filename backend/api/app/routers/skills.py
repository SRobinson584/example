from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.access import get_manageable_employee, get_viewable_employee
from app.database import get_db

router = APIRouter(prefix="/employees/{employee_id}/competencies", tags=["skills"])


@router.get("", response_model=list[schemas.EmployeeCompetencyRead])
def list_skills(
    employee: models.Employee = Depends(get_viewable_employee), db: Session = Depends(get_db)
):
    stmt = select(models.EmployeeCompetency).where(
        models.EmployeeCompetency.employee_id == employee.id
    )
    return db.scalars(stmt).all()


@router.get("/{link_id}", response_model=schemas.EmployeeCompetencyRead)
def get_skill(
    link_id: int,
    employee: models.Employee = Depends(get_viewable_employee),
    db: Session = Depends(get_db),
):
    link = db.get(models.EmployeeCompetency, link_id)
    if not link or link.employee_id != employee.id:
        raise HTTPException(status_code=404, detail="Competency assignment not found")
    return link


@router.post("", response_model=schemas.EmployeeCompetencyRead, status_code=201)
def add_skill(
    payload: schemas.EmployeeCompetencyCreate,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    if not db.get(models.Competency, payload.competency_id):
        raise HTTPException(status_code=404, detail="Competency not found")
    link = models.EmployeeCompetency(employee_id=employee.id, **payload.model_dump())
    db.add(link)
    db.commit()
    db.refresh(link)
    return link


@router.patch("/{link_id}", response_model=schemas.EmployeeCompetencyRead)
def update_skill(
    link_id: int,
    payload: schemas.EmployeeCompetencyUpdate,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    link = db.get(models.EmployeeCompetency, link_id)
    if not link or link.employee_id != employee.id:
        raise HTTPException(status_code=404, detail="Competency assignment not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(link, field, value)
    db.commit()
    db.refresh(link)
    return link


@router.delete("/{link_id}", status_code=204)
def delete_skill(
    link_id: int,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    link = db.get(models.EmployeeCompetency, link_id)
    if not link or link.employee_id != employee.id:
        raise HTTPException(status_code=404, detail="Competency assignment not found")
    db.delete(link)
    db.commit()
