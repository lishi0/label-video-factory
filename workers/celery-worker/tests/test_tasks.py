from worker.celery_app import ping_task


def test_ping_task() -> None:
    result = ping_task.apply(args=("hello",)).get(timeout=5)
    assert result["status"] == "ok"
    assert result["message"] == "hello"
