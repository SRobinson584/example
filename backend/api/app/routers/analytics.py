from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import models, schemas
from app.access import visible_employee_ids
from app.database import get_db
from app.security import get_current_user

router = APIRouter(
    prefix="/analytics",
    tags=["analytics"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/skill-gaps", response_model=list[schemas.SkillGapRow])
def skill_gaps(
    db: Session = Depends(get_db), user: models.User = Depends(get_current_user)
):
    """Employees whose current competency level is below the level their role
    requires. Scoped: employees see only their own gaps, managers see their
    team, HR sees the whole organisation."""
    stmt = (
        select(models.EmployeeCompetency, models.Employee, models.Competency)
        .join(models.Employee, models.EmployeeCompetency.employee_id == models.Employee.id)
        .join(
            models.Competency,
            models.EmployeeCompetency.competency_id == models.Competency.id,
        )
        .where(models.EmployeeCompetency.current_level < models.EmployeeCompetency.required_level)
    )

    ids = visible_employee_ids(db, user)
    if ids is not None:
        if not ids:
            return []
        stmt = stmt.where(models.Employee.id.in_(ids))

    rows = []
    for link, employee, competency in db.execute(stmt):
        rows.append(
            schemas.SkillGapRow(
                employee_id=employee.id,
                employee_name=f"{employee.first_name} {employee.last_name}",
                competency=competency.name,
                current_level=link.current_level,
                required_level=link.required_level,
                gap=link.required_level - link.current_level,
            )
        )
    return rows
