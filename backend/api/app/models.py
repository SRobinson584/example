from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

# Allowed user roles for role-based access control.
ROLES = ("employee", "manager", "hr")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="employee")
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    employee: Mapped[Employee | None] = relationship("Employee")


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)

    employees: Mapped[list[Employee]] = relationship(back_populates="department")


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    first_name: Mapped[str] = mapped_column(String(80))
    last_name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    job_title: Mapped[str] = mapped_column(String(120))
    hire_date: Mapped[date] = mapped_column(Date)

    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"))
    manager_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    department: Mapped[Department | None] = relationship(back_populates="employees")
    manager: Mapped[Employee | None] = relationship(remote_side=[id], backref="reports")

    reviews: Mapped[list[PerformanceReview]] = relationship(
        back_populates="employee", cascade="all, delete-orphan"
    )
    competencies: Mapped[list[EmployeeCompetency]] = relationship(
        back_populates="employee", cascade="all, delete-orphan"
    )
    trainings: Mapped[list[TrainingRecord]] = relationship(
        back_populates="employee", cascade="all, delete-orphan"
    )
    development_plans: Mapped[list[DevelopmentPlan]] = relationship(
        back_populates="employee", cascade="all, delete-orphan"
    )
    career_goals: Mapped[list[CareerGoal]] = relationship(
        back_populates="employee", cascade="all, delete-orphan"
    )


class PerformanceReview(Base):
    __tablename__ = "performance_reviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    review_period: Mapped[str] = mapped_column(String(40))  # e.g. "2025-H1"
    rating: Mapped[int] = mapped_column(Integer)  # 1-5
    summary: Mapped[str | None] = mapped_column(Text)
    reviewer: Mapped[str | None] = mapped_column(String(160))
    reviewed_on: Mapped[date] = mapped_column(Date)

    employee: Mapped[Employee] = relationship(back_populates="reviews")


class Competency(Base):
    __tablename__ = "competencies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    category: Mapped[str | None] = mapped_column(String(80))

    employee_links: Mapped[list[EmployeeCompetency]] = relationship(back_populates="competency")


class EmployeeCompetency(Base):
    """An employee's proficiency in a competency, plus the level the role requires."""

    __tablename__ = "employee_competencies"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    competency_id: Mapped[int] = mapped_column(ForeignKey("competencies.id"))
    current_level: Mapped[int] = mapped_column(Integer)  # 1-5
    required_level: Mapped[int] = mapped_column(Integer)  # 1-5

    employee: Mapped[Employee] = relationship(back_populates="competencies")
    competency: Mapped[Competency] = relationship(back_populates="employee_links")


class TrainingRecord(Base):
    __tablename__ = "training_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    title: Mapped[str] = mapped_column(String(160))
    provider: Mapped[str | None] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(40), default="planned")  # planned/in_progress/completed
    completed_on: Mapped[date | None] = mapped_column(Date)

    employee: Mapped[Employee] = relationship(back_populates="trainings")


class DevelopmentPlan(Base):
    __tablename__ = "development_plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(40), default="planned")  # planned/in_progress/completed
    target_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    employee: Mapped[Employee] = relationship(back_populates="development_plans")


class CareerGoal(Base):
    __tablename__ = "career_goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(40), default="active")  # active/achieved/on_hold
    target_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    employee: Mapped[Employee] = relationship(back_populates="career_goals")
