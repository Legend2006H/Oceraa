import uuid
from pydantic import BaseModel, ConfigDict


class ScanUploadResponse(BaseModel):
    job_id: uuid.UUID
    status: str = "ACCEPTED"
    assessment_id: uuid.UUID
    total_pages: int
    s3_key: str

    model_config = ConfigDict(from_attributes=True)
