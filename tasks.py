import os
import time

from celery.utils.log import get_task_logger

from celery_app import app

logger = get_task_logger(__name__)


@app.task(bind=True, name="tasks.sleeper")
def sleeper(self, seconds: float, tick: float = 1.0) -> dict:
    seconds = float(seconds)
    tick = float(tick)

    pid = os.getpid()
    logger.info("start sleeper id=%s seconds=%.2f tick=%.2f pid=%s", self.request.id, seconds, tick, pid)

    started = time.time()
    elapsed = 0.0
    while elapsed < seconds:
        time.sleep(min(tick, seconds - elapsed))
        elapsed = time.time() - started
        self.update_state(
            state="PROGRESS",
            meta={"elapsed": round(elapsed, 2), "total": seconds, "pid": pid},
        )
        logger.info("progress sleeper id=%s elapsed=%.2f/%.2f pid=%s", self.request.id, elapsed, seconds, pid)

    logger.info("finish sleeper id=%s pid=%s", self.request.id, pid)
    return {"slept": seconds, "pid": pid}
