from concurrent.futures import ThreadPoolExecutor
import json

from app.services.user_service import UserService


def test_parallel_account_updates_do_not_overwrite_other_accounts(tmp_path) -> None:
    service = UserService(str(tmp_path))
    first = service.create_user(email="first@example.com", name="First", password="password-1")
    second = service.create_user(email="second@example.com", name="Second", password="password-2")

    with ThreadPoolExecutor(max_workers=2) as executor:
        list(executor.map(
            lambda item: service.update_preferences(item[0], {"custom_provider_endpoint": item[1]}),
            ((first.user_id, "https://first.example/v1"), (second.user_id, "https://second.example/v1")),
        ))

    assert service.get_by_id(first.user_id).preferences["custom_provider_endpoint"] == "https://first.example/v1"
    assert service.get_by_id(second.user_id).preferences["custom_provider_endpoint"] == "https://second.example/v1"


def test_legacy_account_gets_one_persisted_immutable_uuid(tmp_path) -> None:
    users_dir = tmp_path / "users"
    users_dir.mkdir()
    (users_dir / "users.json").write_text(json.dumps({"old-email@example.com": {
        "email": "old-email@example.com", "password_hash": "unused", "role": "member", "status": "active",
    }}), encoding="utf-8")
    service = UserService(str(tmp_path))

    first = service.list_users()[0].user_id
    second = UserService(str(tmp_path)).list_users()[0].user_id

    assert first == second
    assert json.loads((users_dir / "users.json").read_text(encoding="utf-8"))[first]["user_id"] == first
