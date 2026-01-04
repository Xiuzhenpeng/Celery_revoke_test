import os

from celery import Celery


def _env(name: str, default: str) -> str:
    value = os.environ.get(name)
    return value if value else default


BROKER_URL = _env("CELERY_BROKER_URL", "redis://localhost:6379/0")
RESULT_BACKEND = _env("CELERY_RESULT_BACKEND", "redis://localhost:6379/1")

app = Celery(
    "celery_revoke_test",
    broker=BROKER_URL,
    backend=RESULT_BACKEND,
    include=["tasks"],
)

app.conf.update(
    broker_connection_retry_on_startup=True,
    task_track_started=True,
    task_ignore_result=False,
    result_expires=3600,
    worker_send_task_events=True,
    task_send_sent_event=True,
)
