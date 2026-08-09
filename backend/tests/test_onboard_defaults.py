"""Regression tests for onboarding defaults masking and secret restoration."""

import unittest

from backend.app.api.onboard import _mask_url_password, _restore_masked_secret


class MaskUrlPasswordTests(unittest.TestCase):
    def test_postgres_user_and_password_masked(self) -> None:
        url = "postgresql+asyncpg://postgres:sup3rsecret@postgres:5432/elseware"
        self.assertEqual(
            _mask_url_password(url),
            "postgresql+asyncpg://postgres:****@postgres:5432/elseware",
        )

    def test_redis_empty_username_password_masked(self) -> None:
        url = "redis://:9baa155979af09761abf1552b1b76326@redis:6379/0"
        self.assertEqual(_mask_url_password(url), "redis://:****@redis:6379/0")

    def test_url_without_credentials_unchanged(self) -> None:
        self.assertEqual(_mask_url_password("redis://redis:6379/0"), "redis://redis:6379/0")

    def test_empty_and_none_safe(self) -> None:
        self.assertEqual(_mask_url_password(""), "")
        self.assertEqual(_mask_url_password(None), "")


class RestoreMaskedSecretTests(unittest.TestCase):
    def test_masked_password_restored_from_current(self) -> None:
        masked = "postgresql+asyncpg://postgres:****@postgres:5432/elseware"
        current = "postgresql+asyncpg://postgres:sup3rsecret@postgres:5432/elseware"
        self.assertEqual(_restore_masked_secret(masked, current), current)

    def test_masked_redis_password_restored(self) -> None:
        masked = "redis://:****@redis:6379/0"
        current = "redis://:realsecret@redis:6379/0"
        self.assertEqual(_restore_masked_secret(masked, current), current)

    def test_unmasked_value_passes_through(self) -> None:
        value = "redis://:brandnew@redis:6379/0"
        self.assertEqual(_restore_masked_secret(value, "redis://:old@redis:6379/0"), value)

    def test_masked_without_current_password_cleared(self) -> None:
        self.assertEqual(_restore_masked_secret("redis://:****@redis:6379/0", ""), "redis://:@redis:6379/0")


if __name__ == "__main__":
    unittest.main()
