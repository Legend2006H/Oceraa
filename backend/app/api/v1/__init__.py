from app.api.v1.assessments import router as assessments_router
from app.api.v1.auth import router as auth_router
from app.api.v1.booklets import router as booklets_router
from app.api.v1.courses import router as courses_router
from app.api.v1.health import router as health_router
from app.api.v1.intake import router as intake_router
from app.api.v1.jobs import router as jobs_router

__all__ = [
    "assessments_router",
    "auth_router",
    "booklets_router",
    "courses_router",
    "health_router",
    "intake_router",
    "jobs_router",
]
