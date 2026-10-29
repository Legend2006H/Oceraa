from fastapi import APIRouter, Response, status
from pydantic import BaseModel
from app.db.session import check_db_connection
from app.core.storage import check_storage_connection

router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    database: str
    storage: str


@router.get("/health", response_model=HealthResponse)
def get_health(response: Response) -> HealthResponse:
    db_ok = check_db_connection()
    storage_ok = check_storage_connection()

    db_status = "connected" if db_ok else "disconnected"
    storage_status = "connected" if storage_ok else "disconnected"

    if db_ok and storage_ok:
        overall_status = "healthy"
        response.status_code = status.HTTP_200_OK
    else:
        overall_status = "degraded"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status=overall_status,
        database=db_status,
        storage=storage_status,
    )
