from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

from app.services.image_quota_service import ImageQuotaExceeded, ImageQuotaService
from app.services.user_service import UserService


def test_multiple_windows_are_conjunctive_and_reservations_are_atomic(tmp_path: Path) -> None:
    service = ImageQuotaService(str(tmp_path))
    service.set_rules(["u1"], [{"window": "five_hour", "limit": 3}, {"window": "day", "limit": 10}])
    service.reserve("u1", 2)
    status = service.status("u1")
    assert {item["window"]: item["remaining"] for item in status["rules"]} == {"five_hour": 1, "day": 8}
    with pytest.raises(ImageQuotaExceeded):
        service.reserve("u1", 2)


def test_same_window_is_replaced_and_release_rolls_back(tmp_path: Path) -> None:
    service = ImageQuotaService(str(tmp_path))
    service.set_rules(["u1"], [{"window": "day", "limit": 2}, {"window": "day", "limit": 4}])
    reservation = service.reserve("u1", 3)
    assert service.status("u1")["rules"][0]["remaining"] == 1
    service.release("u1", reservation)
    assert service.status("u1")["rules"][0]["remaining"] == 4


def test_five_hour_window_excludes_old_events(tmp_path: Path) -> None:
    service = ImageQuotaService(str(tmp_path))
    service.set_rules(["u1"], [{"window": "five_hour", "limit": 1}])
    reservation = service.reserve("u1", 1)
    data = service._load()
    data["usage"]["u1"]["events"][0]["at"] = (datetime.now(timezone.utc) - timedelta(hours=6)).isoformat()
    service._save(data)
    assert service.status("u1")["rules"][0]["remaining"] == 1


def test_new_non_system_account_receives_three_image_trial(tmp_path: Path) -> None:
    users = UserService(str(tmp_path))
    admin = users.create_user(email="admin@example.com", name="Admin", password="password123")
    member = users.create_user(email="member@example.com", name="Member", password="password123")
    quota = ImageQuotaService(str(tmp_path))

    assert quota.status(admin.user_id)["unlimited"] is True
    status = quota.status(member.user_id)
    assert status["rules"] == [{"window": "total", "limit": 3, "used": 0, "remaining": 3}]


def test_approved_application_adds_to_total_remaining_quota(tmp_path: Path) -> None:
    service = ImageQuotaService(str(tmp_path))
    service.set_rules(["u1"], [{"window": "total", "limit": 3}])
    service.reserve("u1", 2)
    application = service.apply("u1", 10)
    with pytest.raises(ValueError, match="pending"):
        service.apply("u1", 1)

    reviewed = service.review(application["application_id"], "admin", True)

    assert reviewed and reviewed["status"] == "approved"
    assert reviewed["approved_amount"] == 10
    assert service.status("u1")["rules"] == [{"window": "total", "limit": 13, "used": 2, "remaining": 11}]
