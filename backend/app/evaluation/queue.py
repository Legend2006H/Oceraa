import asyncio
from collections import deque
import logging
import time
from typing import Any, Callable, Coroutine, Deque, Dict, Optional, Tuple

from app.core.config import settings

logger = logging.getLogger(__name__)


class RateLimitedEvaluationQueue:
    """
    Asynchronous task queue throttled to a strict maximum dispatch rate
    (default: 50 requests per minute) using a rolling sliding-window rate limiter.
    """

    def __init__(
        self,
        rate_limit_rpm: Optional[int] = None,
        concurrency: int = 5,
        time_fn: Optional[Callable[[], float]] = None,
        sleep_fn: Optional[Callable[[float], Coroutine[Any, Any, None]]] = None,
    ):
        self.rate_limit_rpm = (
            rate_limit_rpm if rate_limit_rpm is not None else settings.EVALUATION_RATE_LIMIT_RPM
        )
        if self.rate_limit_rpm <= 0:
            raise ValueError("rate_limit_rpm must be greater than or equal to 1")
        self.concurrency = concurrency
        self._time_fn = time_fn or time.monotonic
        self._sleep_fn = sleep_fn or asyncio.sleep

        # Timestamps of dispatched requests in the current 60-second window
        self._dispatch_timestamps: Deque[float] = deque()
        self._lock = asyncio.Lock()

        # Task queue and worker state
        self._queue: asyncio.Queue[
            Tuple[Callable[..., Coroutine[Any, Any, Any]], Tuple[Any, ...], Dict[str, Any], asyncio.Future[Any]]
        ] = asyncio.Queue()
        self._workers: list[asyncio.Task[None]] = []
        self._running = False
        self._total_processed = 0

    @property
    def queue_depth(self) -> int:
        """Current number of tasks waiting in queue."""
        return self._queue.qsize()

    @property
    def total_processed(self) -> int:
        """Total number of tasks processed since initialization."""
        return self._total_processed

    def get_recent_dispatch_count(self) -> int:
        """Returns the number of dispatches recorded in the active 60s window."""
        now = self._time_fn()
        cutoff = now - 60.0
        # Clean expired timestamps
        while self._dispatch_timestamps and self._dispatch_timestamps[0] <= cutoff:
            self._dispatch_timestamps.popleft()
        return len(self._dispatch_timestamps)

    async def acquire_permit(self) -> float:
        """
        Acquires a rate-limit dispatch permit, pausing if 50 req/min has been reached.
        Returns the duration slept (0.0 if immediately permitted).
        """
        slept_duration = 0.0
        async with self._lock:
            while True:
                now = self._time_fn()
                cutoff = now - 60.0

                # Prune timestamps outside the rolling 60-second window
                while self._dispatch_timestamps and self._dispatch_timestamps[0] <= cutoff:
                    self._dispatch_timestamps.popleft()

                if len(self._dispatch_timestamps) < self.rate_limit_rpm:
                    # Permit granted
                    self._dispatch_timestamps.append(now)
                    return slept_duration

                # Rate limit reached; calculate delay until the oldest dispatch rolls past 60s
                oldest_timestamp = self._dispatch_timestamps[0]
                wait_time = max(0.001, (oldest_timestamp + 60.0) - now)
                logger.debug(
                    f"Rate limit hit ({self.rate_limit_rpm} req/min). Waiting {wait_time:.3f}s for permit."
                )
                await self._sleep_fn(wait_time)
                slept_duration += wait_time

    async def execute(
        self,
        func: Callable[..., Coroutine[Any, Any, Any]],
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        """
        Executes an async task directly through the rate limiter.
        """
        await self.acquire_permit()
        return await func(*args, **kwargs)

    async def submit(
        self,
        func: Callable[..., Coroutine[Any, Any, Any]],
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        """
        Enqueues a task and returns a Future that resolves with the task result once executed.
        If background workers are not active, starts a single worker automatically.
        """
        loop = asyncio.get_running_loop()
        future: asyncio.Future[Any] = loop.create_future()
        await self._queue.put((func, args, kwargs, future))

        if not self._running:
            self.start_workers(count=1)

        return await future

    async def _worker_loop(self) -> None:
        """Worker loop continuously popping and executing rate-limited tasks."""
        while self._running:
            try:
                # Wait for next queued task with timeout to allow graceful exit
                task_item = await asyncio.wait_for(self._queue.get(), timeout=0.5)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break

            func, args, kwargs, future = task_item
            try:
                await self.acquire_permit()
                result = await func(*args, **kwargs)
                if not future.done():
                    future.set_result(result)
            except Exception as exc:
                if not future.done():
                    future.set_exception(exc)
            finally:
                self._total_processed += 1
                self._queue.task_done()

    def start_workers(self, count: Optional[int] = None) -> None:
        """Starts worker pool for background processing."""
        if self._running:
            return
        self._running = True
        worker_count = count or self.concurrency
        for i in range(worker_count):
            task = asyncio.create_task(self._worker_loop(), name=f"eval-worker-{i}")
            self._workers.append(task)

    async def stop_workers(self) -> None:
        """Gracefully stops background worker pool."""
        self._running = False
        for task in self._workers:
            task.cancel()
        if self._workers:
            await asyncio.gather(*self._workers, return_exceptions=True)
            self._workers.clear()

    async def drain(self) -> None:
        """Waits until all currently enqueued tasks have been processed."""
        await self._queue.join()
