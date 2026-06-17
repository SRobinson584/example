from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.access import get_manageable_employee, get_viewable_employee
from app.database import get_db

router = APIRouter(prefix="/employees/{employee_id}/training", tags=["training"])


@router.get("", response_model=list[schemas.TrainingRead])
def list_training(
    employee: models.Employee = Depends(get_viewable_employee), db: Session = Depends(get_db)
):
    stmt = select(models.TrainingRecord).where(models.TrainingRecord.employee_id == employee.id)
    return db.scalars(stmt).all()


@router.get("/{record_id}", response_model=schemas.TrainingRead)
def get_training(
    record_id: int,
    employee: models.Employee = Depends(get_viewable_employee),
    db: Session = Depends(get_db),
):
    record = db.get(models.TrainingRecord, record_id)
    if not record or record.employee_id != employee.id:
        raise HTTPException(status_code=404, detail="Training record not found")
    return record


@router.post("", response_model=schemas.TrainingRead, status_code=201)
def add_training(
    payload: schemas.TrainingCreate,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    record = models.TrainingRecord(employee_id=employee.id, **payload.model_dump())
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.patch("/{record_id}", response_model=schemas.TrainingRead)
def update_training(
    record_id: int,
    payload: schemas.TrainingUpdate,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    record = db.get(models.TrainingRecord, record_id)
    if not record or record.employee_id != employee.id:
        raise HTTPException(status_code=404, detail="Training record not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(record, field, value)
    db.commit()
    db.refresh(record)
    return record


@router.delete("/{record_id}", status_code=204)
def delete_training(
    record_id: int,
    employee: models.Employee = Depends(get_manageable_employee),
    db: Session = Depends(get_db),
):
    record = db.get(models.TrainingRecord, record_id)
    if not record or record.employee_id != employee.id:
        raise HTTPException(status_code=404, detail="Training record not found")
    db.delete(record)
    db.commit()
