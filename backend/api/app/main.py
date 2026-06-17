from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.config import settings
from app.database import Base, engine
from app.routers import (
    analytics,
    auth,
    career_goals,
    competencies,
    development_plans,
    employees,
    skills,
    training,
)

# Create tables on startup. For real migrations, swap this for Alembic.
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="ACME Performance & Development API",
    version="0.1.0",
    description="Backend for the ACME employee performance and development platform.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(employees.router)
app.include_router(training.router)
app.include_router(skills.router)
app.include_router(development_plans.router)
app.include_router(career_goals.router)
app.include_router(competencies.router)
app.include_router(analytics.router)


@app.get("/health", tags=["health"])
def health():
    """Liveness check that also confirms the database connection works."""
    db_ok = True
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {"status": "ok", "database": "connected" if db_ok else "unavailable"}
