from concurrent.futures import ThreadPoolExecutor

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
