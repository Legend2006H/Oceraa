from contextlib import asynccontextmanager
import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy import text
from app.core.config import settings
from app.core.storage import LOCAL_STORAGE_DIR
from app.db.base import Base
from app.db.session import engine, SessionLocal
from app.db.seed import seed_database
from app.api.v1.health import router as health_router
from app.api.v1.auth import router as auth_router
from app.api.v1.courses import router as courses_router
from app.api.v1.assessments import router as assessments_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.booklets import router as booklets_router
from app.api.v1.student import router as student_router
from app.api.v1.inquiries import router as inquiries_router
from app.api.v1.intake import router as intake_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Auto-seed initial demo dataset if database is empty
    try:
        db = SessionLocal()
        try:
            seed_database(db)
        finally:
            db.close()
    except Exception as exc:
        print(f"[Lifespan] Database seed note: {exc}")
    yield
    # Shutdown tasks if needed


app = FastAPI(
    title=settings.PROJECT_NAME,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(courses_router, prefix="/api/v1/courses", tags=["courses"])
app.include_router(assessments_router, prefix="/api/v1/assessments", tags=["assessments"])
app.include_router(jobs_router, prefix="/api/v1/jobs", tags=["jobs"])
app.include_router(booklets_router, prefix="/api/v1/booklets", tags=["booklets"])
app.include_router(student_router, prefix="/api/v1/student", tags=["student"])
app.include_router(inquiries_router, prefix="/api/v1", tags=["inquiries"])
app.include_router(intake_router, prefix="/api/v1/intake", tags=["intake"])


@app.api_route("/api/v1/storage/{key:path}", methods=["GET", "HEAD"])
def serve_storage_file(key: str):
    path = os.path.join(LOCAL_STORAGE_DIR, key)
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found in storage")
    return FileResponse(path)


@app.post("/api/v1/seed")
def trigger_seed():
    db = SessionLocal()
    try:
        result = seed_database(db)
        return result
    finally:
        db.close()


@app.get("/")
def root():
    return {
        "message": "Oceraa Backend API",
        "docs": "/docs",
        "health": "/api/v1/health",
    }
