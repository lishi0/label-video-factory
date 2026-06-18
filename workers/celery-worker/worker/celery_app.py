import os
import time

from celery import Celery

broker_url = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/1")
result_backend = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")

celery_app = Celery("lvf_worker", broker=broker_url, backend=result_backend)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
)


@celery_app.task(name="worker.ping")
def ping_task(message: str = "pong") -> dict[str, str]:
    time.sleep(0.1)
    return {"status": "ok", "message": message, "worker": "celery-worker"}
