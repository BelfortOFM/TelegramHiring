"""
Scheduler management — wraps APScheduler's AsyncIOScheduler.

Provides a clean interface to start, stop, and reconfigure the recurring
send job without the rest of the app needing to know APScheduler internals.

Job ID: AUTO_SEND_JOB_ID (constant) — there is exactly one send job at any time.
"""
import logging
from datetime import datetime, timezone
from typing import Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from sender.service import SenderService

logger = logging.getLogger(__name__)

AUTO_SEND_JOB_ID = "auto_send"


class SchedulerManager:
    """
    Thin wrapper around AsyncIOScheduler.

    Usage
    -----
    manager = SchedulerManager(sender_service)
    manager.start()                        # start the scheduler engine
    manager.schedule("minutes", 30)        # add / replace the send job
    manager.stop_job()                     # remove the send job
    manager.shutdown()                     # stop the engine
    """

    def __init__(self, sender_service: SenderService) -> None:
        self.sender = sender_service
        self.scheduler = AsyncIOScheduler(timezone="UTC")
        self._running = False

    # ── Lifecycle ──────────────────────────────────────────────────────────────

    def start(self) -> None:
        """Start the APScheduler engine (does not add any jobs yet)."""
        if not self.scheduler.running:
            self.scheduler.start()
            self._running = True
            logger.info("Scheduler engine started")

    def shutdown(self) -> None:
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)
            logger.info("Scheduler engine stopped")

    # ── Job management ─────────────────────────────────────────────────────────

    def schedule(self, freq_type: str, freq_value: Optional[str] = None) -> str:
        """
        Add (or replace) the auto-send job.

        Parameters
        ----------
        freq_type  : "minutes" | "hours" | "daily"
        freq_value : str(int) for minutes/hours, "HH:MM" for daily

        Returns a human-readable description of the schedule.
        """
        self._remove_job()

        if freq_type == "minutes":
            n = int(freq_value or 30)
            trigger = IntervalTrigger(minutes=n)
            description = f"every {n} minute(s)"

        elif freq_type == "hours":
            n = int(freq_value or 1)
            trigger = IntervalTrigger(hours=n)
            description = f"every {n} hour(s)"

        elif freq_type == "daily":
            parts = (freq_value or "09:00").split(":")
            hour, minute = int(parts[0]), int(parts[1])
            trigger = CronTrigger(hour=hour, minute=minute, timezone="UTC")
            description = f"daily at {freq_value} UTC"

        else:
            raise ValueError(f"Unknown frequency type: {freq_type!r}")

        self.scheduler.add_job(
            self._run_send_job,
            trigger=trigger,
            id=AUTO_SEND_JOB_ID,
            replace_existing=True,
            max_instances=1,      # prevent overlap if a run takes long
            misfire_grace_time=60,
        )

        next_run = self.next_run_time()
        logger.info("Auto-send job scheduled: %s | next run: %s", description, next_run)
        return description

    def stop_job(self) -> None:
        """Remove the send job without stopping the scheduler engine."""
        self._remove_job()
        logger.info("Auto-send job removed")

    def is_job_running(self) -> bool:
        return self.scheduler.get_job(AUTO_SEND_JOB_ID) is not None

    def next_run_time(self) -> Optional[datetime]:
        job = self.scheduler.get_job(AUTO_SEND_JOB_ID)
        return job.next_run_time if job else None

    # ── Internal ───────────────────────────────────────────────────────────────

    def _remove_job(self) -> None:
        if self.scheduler.get_job(AUTO_SEND_JOB_ID):
            self.scheduler.remove_job(AUTO_SEND_JOB_ID)

    async def _run_send_job(self) -> None:
        """The actual async job function invoked by APScheduler."""
        logger.info("Scheduler tick: starting send_to_all_groups")
        try:
            summary = await self.sender.send_to_all_groups()
            logger.info("Scheduler tick done: %s", summary)
        except Exception:  # noqa: BLE001
            logger.exception("Unhandled error in scheduled send job")
