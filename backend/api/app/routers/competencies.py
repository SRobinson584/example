from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_db
from app.security import get_current_user, require_roles

router = APIRouter(
    prefix="/competencies",
    tags=["competencies"],
    dependencies=[Depends(get_current_user)],
)


hr_only = require_roles("hr")


def _get_competency(db: Session, competency_id: int) -> models.Competency:
    competency = db.get(models.Competency, competency_id)
    if not competency:
        raise HTTPException(status_code=404, detail="Competency not found")
    return competency


@router.get("", response_model=list[schemas.CompetencyRead])
def list_competencies(db: Session = Depends(get_db)):
    return db.scalars(select(models.Competency).order_by(models.Competency.name)).all()


@router.get("/{competency_id}", response_model=schemas.CompetencyRead)
def get_competency(competency_id: int, db: Session = Depends(get_db)):
    return _get_competency(db, competency_id)


@router.post(
    "", response_model=schemas.CompetencyRead, status_code=201,
    dependencies=[Depends(hr_only)],
)
def create_competency(payload: schemas.CompetencyCreate, db: Session = Depends(get_db)):
    if db.scalar(select(models.Competency).where(models.Competency.name == payload.name)):
        raise HTTPException(status_code=409, detail="Competency already exists")
    competency = models.Competency(**payload.model_dump())
    db.add(competency)
    db.commit()
    db.refresh(competency)
    return competency


@router.patch(
    "/{competency_id}", response_model=schemas.CompetencyRead,
    dependencies=[Depends(hr_only)],
)
def update_competency(
    competency_id: int, payload: schemas.CompetencyUpdate, db: Session = Depends(get_db)
):
    competency = _get_competency(db, competency_id)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] != competency.name:
        if db.scalar(select(models.Competency).where(models.Competency.name == data["name"])):
            raise HTTPException(status_code=409, detail="Competency already exists")
    for field, value in data.items():
        setattr(competency, field, value)
    db.commit()
    db.refresh(competency)
    return competency


@router.delete(
    "/{competency_id}", status_code=204, dependencies=[Depends(hr_only)]
)
def delete_competency(competency_id: int, db: Session = Depends(get_db)):
    competency = _get_competency(db, competency_id)
    in_use = db.scalar(
        select(models.EmployeeCompetency).where(
            models.EmployeeCompetency.competency_id == competency_id
        )
    )
    if in_use:
        raise HTTPException(
            status_code=409,
            detail="Competency is assigned to employees; remove those assignments first",
        )
    db.delete(competency)
    db.commit()
