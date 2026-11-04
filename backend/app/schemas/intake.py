import uuid
from typing import Optional
from pydantic import BaseModel, ConfigDict


class ScanUploadResponse(BaseModel):
    job_id: uuid.UUID
    status: str = "ACCEPTED"
    assessment_id: uuid.UUID
    total_pages: int
    s3_key: str

    model_config = ConfigDict(from_attributes=True)


class MobileScanResponse(BaseModel):
    booklet_id: uuid.UUID
    assessment_id: uuid.UUID
    page_count: int
    s3_key: str
    triage_status: str
    student_id: Optional[uuid.UUID] = None
    roll_number_detected: Optional[str] = None
    status: str = "COMPLETED"

    model_config = ConfigDict(from_attributes=True)

