"""Planificateur intégré (APScheduler), heure de Paris. Un seul réplica Railway."""
from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from . import pipeline
from .config import settings

log = logging.getLogger(__name__)
_scheduler: BackgroundScheduler | None = None


def _collect_and_process() -> None:
    pipeline.run_task("collect", pipeline.collect)
    pipeline.run_task("process", pipeline.process)


def start() -> None:
    global _scheduler
    if not settings.scheduler_enabled or _scheduler is not None:
        return
    tz = settings.timezone
    ch, cm = settings.compose_time.split(":")
    ph, pm = settings.publish_time.split(":")
    s = BackgroundScheduler(timezone=tz, job_defaults={"coalesce": True, "max_instances": 1, "misfire_grace_time": 1800})
    s.add_job(_collect_and_process, CronTrigger(hour=settings.collect_hours, minute=5, timezone=tz), id="collect")
    s.add_job(lambda: pipeline.run_task("compose", pipeline.compose),
              CronTrigger(hour=int(ch), minute=int(cm), timezone=tz), id="compose")
    s.add_job(lambda: pipeline.run_task("publish", pipeline.publish),
              CronTrigger(hour=int(ph), minute=int(pm), timezone=tz), id="publish")
    # Filet de sécurité : si la publication de 7 h a été manquée (redémarrage), on rattrape.
    s.add_job(lambda: pipeline.run_task("publish", pipeline.publish),
              CronTrigger(minute="*/15", timezone=tz), id="publish_catchup")
    s.add_job(lambda: pipeline.run_task("purge", pipeline.purge),
              CronTrigger(hour=3, minute=0, timezone=tz), id="purge")
    s.start()
    _scheduler = s
    log.info("Planificateur démarré (%s)", tz)


def jobs() -> list[dict]:
    if _scheduler is None:
        return []
    return [{"id": j.id, "next": j.next_run_time} for j in _scheduler.get_jobs()]


def shutdown() -> None:
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
