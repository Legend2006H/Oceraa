import asyncio
import json
import logging
import uuid
from typing import Any, AsyncGenerator, Dict, List, Optional

logger = logging.getLogger(__name__)


class JobState:
    def __init__(self, job_id: str, metadata: Optional[Dict[str, Any]] = None):
        self.job_id = job_id
        self.metadata = metadata or {}
        self.history: List[Dict[str, Any]] = []
        self.subscribers: List[tuple[asyncio.Queue, asyncio.AbstractEventLoop]] = []
        self.is_terminal: bool = False


class JobTracker:
    def __init__(self):
        self._jobs: Dict[str, JobState] = {}

    def register_job(
        self,
        job_id: uuid.UUID | str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        jid = str(job_id)
        if jid not in self._jobs:
            self._jobs[jid] = JobState(job_id=jid, metadata=metadata)

    def get_job(self, job_id: uuid.UUID | str) -> Optional[JobState]:
        return self._jobs.get(str(job_id))

    def publish_event(
        self,
        job_id: uuid.UUID | str,
        event: str,
        data: Dict[str, Any],
    ) -> None:
        jid = str(job_id)
        if jid not in self._jobs:
            self.register_job(jid)
        job = self._jobs[jid]
        event_payload = {"event": event, "data": data}
        job.history.append(event_payload)
        if event in ("complete", "error"):
            job.is_terminal = True

        for queue, loop in list(job.subscribers):
            try:
                if loop.is_closed():
                    continue
                loop.call_soon_threadsafe(queue.put_nowait, event_payload)
            except Exception as e:
                logger.warning(f"Failed to put event in subscriber queue for job {jid}: {e}")

    async def stream_events(self, job_id: uuid.UUID | str) -> AsyncGenerator[str, None]:
        jid = str(job_id)
        job = self._jobs.get(jid)
        if job is None:
            raise KeyError(f"Job {jid} not found")

        loop = asyncio.get_running_loop()
        queue: asyncio.Queue = asyncio.Queue()
        subscriber_entry = (queue, loop)
        # Add to subscribers and capture history length atomically with subscription
        start_index = len(job.history)
        job.subscribers.append(subscriber_entry)

        try:
            # 1. Replay historical events recorded before subscription
            for past_event in job.history[:start_index]:
                event_type = past_event["event"]
                event_data = json.dumps(past_event["data"])
                yield f"event: {event_type}\ndata: {event_data}\n\n"
                if event_type in ("complete", "error"):
                    return

            # 2. Stream live events from subscriber queue until terminal event is reached
            while True:
                try:
                    event_payload = await asyncio.wait_for(queue.get(), timeout=30.0)
                except asyncio.TimeoutError:
                    if job.is_terminal and queue.empty():
                        break
                    # Keep-alive comment line for SSE connections
                    yield ": ping\n\n"
                    continue

                event_type = event_payload["event"]
                event_data = json.dumps(event_payload["data"])
                yield f"event: {event_type}\ndata: {event_data}\n\n"

                if event_type in ("complete", "error"):
                    break
        finally:
            if subscriber_entry in job.subscribers:
                job.subscribers.remove(subscriber_entry)

    def clear(self) -> None:
        self._jobs.clear()


job_tracker = JobTracker()
