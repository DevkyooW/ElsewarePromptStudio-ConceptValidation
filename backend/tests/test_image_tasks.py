from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

from app.services.image_task_service import ImageTaskService


def test_parallel_task_writes_are_queued_without_lost_records(tmp_path: Path) -> None:
    services = [ImageTaskService(str(tmp_path), max_tasks_per_user=100) for _ in range(4)]
    with ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(lambda index: services[index % 4].create("user-1", source="hub", prompt=str(index)), range(40)))

    tasks = services[0].list_for_user("user-1")
    assert len(tasks) == 40
    assert {task["prompt"] for task in tasks} == {str(index) for index in range(40)}


def test_image_tasks_are_scoped_and_pruned_per_configured_user_limit(tmp_path: Path) -> None:
    service = ImageTaskService(str(tmp_path), max_tasks_per_user=3)
    for index in range(5):
        service.create("user-1", source="hub", prompt=f"prompt {index}")
    service.create("user-2", source="hub", prompt="other")

    assert len(service.list_for_user("user-1")) == 3
    assert len(service.list_for_user("user-2")) == 1
    assert len(service.list_for_user("admin", is_admin=True)) == 4


def test_completed_task_keeps_downloadable_output_copy(tmp_path: Path) -> None:
    service = ImageTaskService(str(tmp_path))
    source = tmp_path / "generated.png"
    source.write_bytes(b"png")
    task = service.create("user-1", source="hub", prompt="draw")
    service.complete(task["task_id"], [{"name": "result.png", "path": str(source)}])
    source.unlink()

    stored = service.file(task["task_id"], "output", 0, "user-1")
    assert stored is not None and stored.read_bytes() == b"png"
    assert service.file(task["task_id"], "output", 0, "user-2") is None


def test_multi_model_group_tracks_child_progress_and_status(tmp_path: Path) -> None:
    service = ImageTaskService(str(tmp_path), max_tasks_per_user=25)
    first = service.create("user-1", source="imagegen-hub", prompt="draw", settings_data={"provider_id": "one", "model_id": "a"})
    second = service.create("user-1", source="imagegen-hub", prompt="draw", settings_data={"provider_id": "two", "model_id": "b"})
    group = service.create_group("user-1", [first["task_id"], second["task_id"]], prompt="draw")

    assert service.get_by_id(first["task_id"])["parent_id"] == group["task_id"]
    service.update(first["task_id"], status="completed", progress=100)
    service.update(second["task_id"], status="running", progress=20)
    assert service.get_by_id(group["task_id"])["status"] == "running"
    assert service.get_by_id(group["task_id"])["progress"] == 60

    service.update(second["task_id"], status="failed", progress=100, error="provider error")
    stored = service.get_by_id(group["task_id"])
    assert stored["status"] == "completed"
    assert stored["progress"] == 100
