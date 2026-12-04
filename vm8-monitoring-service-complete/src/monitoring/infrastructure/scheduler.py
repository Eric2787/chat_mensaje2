import asyncio
import logging
logger = logging.getLogger(__name__)
class HealthCheckScheduler:
    """Scheduler cooperativo; debe ejecutarse con un solo worker."""
    def __init__(self, use_cases, interval: int) -> None:
        self.use_cases=use_cases; self.interval=interval; self.stop_event=asyncio.Event(); self.task=None
    def start(self) -> None: self.task=asyncio.create_task(self._run(), name="health-check-scheduler")
    async def _run(self) -> None:
        while not self.stop_event.is_set():
            try: await self.use_cases.check_all()
            except Exception: logger.exception("health_check_cycle_failed")
            try: await asyncio.wait_for(self.stop_event.wait(), timeout=self.interval)
            except TimeoutError: pass
    async def stop(self) -> None:
        self.stop_event.set()
        if self.task: await self.task
