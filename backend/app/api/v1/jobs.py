import uuid
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse

from app.core.jobs import job_tracker

router = APIRouter()


@router.get("/{job_id}/stream")
async def stream_job_progress(job_id: uuid.UUID):
    """
    Streams Server-Sent Events (SSE) for job progress, emitting:
      - event: progress
      - event: complete
      - event: error
    Gracefully terminates when the terminal event has occurred.
    """
    job = job_tracker.get_job(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    return StreamingResponse(
        job_tracker.stream_events(job_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
