import os
from pathlib import Path

import pytest

os.environ.setdefault("CELERY_TASK_ALWAYS_EAGER", "True")
os.environ.setdefault("CELERY_TASK_EAGER_PROPAGATES", "True")


def pytest_configure() -> None:
    (Path(__file__).resolve().parents[3] / ".pytest-tmp").mkdir(exist_ok=True)


@pytest.fixture(autouse=True)
def _eager_celery() -> None:
    from worker.celery_app import celery_app

    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True
