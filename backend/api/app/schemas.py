from __future__ import annotations

from datetime import date

from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---- Auth / Users ----
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    employee_id: int | None = None  # optionally link to an existing employee record


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AdminUserCreate(BaseModel):
    """Used by HR to provision accounts with an explicit role."""

    email: EmailStr
    password: str = Field(min_length=8)
    role: Literal["employee", "manager", "hr"] = "employee"
    employee_id: int | None = None


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    role: str
    employee_id: int | None = None


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


# ---- Department ----
class DepartmentBase(BaseModel):
    name: str


class DepartmentCreate(DepartmentBase):
    pass


class DepartmentRead(DepartmentBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


# ---- Employee ----
class EmployeeBase(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    job_title: str
    hire_date: date
    department_id: int | None = None
    manager_id: int | None = None


class EmployeeCreate(EmployeeBase):
    pass


class EmployeeUpdate(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    email: EmailStr | None = None
    job_title: str | None = None
    hire_date: date | None = None
    department_id: int | None = None
    manager_id: int | None = None


class EmployeeRead(EmployeeBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    department: DepartmentRead | None = None


# ---- Performance Review ----
class PerformanceReviewBase(BaseModel):
    review_period: str
    rating: int = Field(ge=1, le=5)
    summary: str | None = None
    reviewer: str | None = None
    reviewed_on: date


class PerformanceReviewCreate(PerformanceReviewBase):
    pass


class PerformanceReviewUpdate(BaseModel):
    review_period: str | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    summary: str | None = None
    reviewer: str | None = None
    reviewed_on: date | None = None


class PerformanceReviewRead(PerformanceReviewBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_id: int


# ---- Competency ----
class CompetencyBase(BaseModel):
    name: str
    category: str | None = None


class CompetencyCreate(CompetencyBase):
    pass


class CompetencyUpdate(BaseModel):
    name: str | None = None
    category: str | None = None


class CompetencyRead(CompetencyBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


# ---- Employee competency (skill level) ----
class EmployeeCompetencyBase(BaseModel):
    competency_id: int
    current_level: int = Field(ge=1, le=5)
    required_level: int = Field(ge=1, le=5)


class EmployeeCompetencyCreate(EmployeeCompetencyBase):
    pass


class EmployeeCompetencyUpdate(BaseModel):
    current_level: int | None = Field(default=None, ge=1, le=5)
    required_level: int | None = Field(default=None, ge=1, le=5)


class EmployeeCompetencyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_id: int
    current_level: int
    required_level: int
    competency: CompetencyRead


# ---- Training ----
class TrainingBase(BaseModel):
    title: str
    provider: str | None = None
    status: Literal["planned", "in_progress", "completed"] = "planned"
    completed_on: date | None = None


class TrainingCreate(TrainingBase):
    pass


class TrainingUpdate(BaseModel):
    title: str | None = None
    provider: str | None = None
    status: Literal["planned", "in_progress", "completed"] | None = None
    completed_on: date | None = None


class TrainingRead(TrainingBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_id: int


# ---- Development plan ----
class DevelopmentPlanBase(BaseModel):
    title: str
    description: str | None = None
    status: Literal["planned", "in_progress", "completed"] = "planned"
    target_date: date | None = None


class DevelopmentPlanCreate(DevelopmentPlanBase):
    pass


class DevelopmentPlanUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    status: Literal["planned", "in_progress", "completed"] | None = None
    target_date: date | None = None


class DevelopmentPlanRead(DevelopmentPlanBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_id: int


# ---- Career goal ----
class CareerGoalBase(BaseModel):
    title: str
    description: str | None = None
    status: Literal["active", "achieved", "on_hold"] = "active"
    target_date: date | None = None


class CareerGoalCreate(CareerGoalBase):
    pass


class CareerGoalUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    status: Literal["active", "achieved", "on_hold"] | None = None
    target_date: date | None = None


class CareerGoalRead(CareerGoalBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_id: int


# ---- Skill gap report ----
class SkillGapRow(BaseModel):
    employee_id: int
    employee_name: str
    competency: str
    current_level: int
    required_level: int
    gap: int
