"""
Elseware Prompt Studio - Onboarding Manager
Manages first-run setup wizard state and validation.
"""

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from .config import settings
from .config_manager import config_manager

logger = logging.getLogger(__name__)


class OnboardStep(BaseModel):
    """Definition of an onboarding step."""

    id: str
    title: str
    description: str
    required: bool = True
    config_section: Optional[str] = None


class PreflightResult(BaseModel):
    """Result of preflight checks."""

    database: bool = False
    redis: bool = False
    ai_api: bool = False
    storage: bool = False
    errors: list[str] = []


class OnboardManager:
    """
    Manages the onboarding process for first-run setup.

    Steps:
    1. Welcome - Introduction
    2. Database - PostgreSQL connection
    3. Redis - Redis connection
    4. Security - JWT, CORS, rate limits
    5. AI - Model configuration
    6. Storage - File paths and limits
    7. Admin - Create first admin account
    8. Complete - Finalize setup
    """

    STEPS: list[OnboardStep] = [
        OnboardStep(
            id="welcome",
            title="Welcome",
            description="Welcome to Elseware Prompt Studio. This wizard will guide you through the initial setup.",
            config_section=None,
        ),
        OnboardStep(
            id="database",
            title="Database Connection",
            description="Configure PostgreSQL database connection.",
            config_section="database",
        ),
        OnboardStep(
            id="redis",
            title="Redis Connection",
            description="Configure Redis for caching and rate limiting.",
            config_section="redis",
        ),
        OnboardStep(
            id="security",
            title="Security Settings",
            description="Configure JWT, CORS, rate limiting, and TLS.",
            config_section="security",
        ),
        OnboardStep(
            id="ai",
            title="AI Configuration",
            description="Configure AI model routing, 9router, and API keys.",
            config_section="ai",
        ),
        OnboardStep(
            id="storage",
            title="Storage Paths",
            description="Configure file storage directories and upload limits.",
            config_section="storage",
        ),
        OnboardStep(
            id="admin",
            title="Create Admin Account",
            description="Create the first administrator account.",
            config_section=None,
        ),
        OnboardStep(
            id="complete",
            title="Setup Complete",
            description="Review your settings and complete the setup.",
            config_section=None,
            required=False,
        ),
    ]

    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)
        self._state_file = self.config_dir / "onboarding.yaml"

    def is_onboarded(self) -> bool:
        """Check if onboarding has been completed."""
        try:
            state = config_manager.load_section("onboarding")
            return state.get("completed", False)
        except Exception:
            return False

    def get_status(self) -> dict:
        """Get current onboarding status."""
        try:
            state = config_manager.load_section("onboarding")
        except Exception:
            state = {
                "completed": False,
                "completed_at": None,
                "completed_steps": [],
                "current_step": None,
            }

        return {
            "completed": state.get("completed", False),
            "completed_at": state.get("completed_at"),
            "completed_steps": state.get("completed_steps", []),
            "current_step": state.get("current_step", "welcome"),
            "steps": [step.model_dump() for step in self.STEPS],
        }

    def complete_step(self, step_id: str, data: dict) -> dict:
        """
        Mark a step as completed and save its config data.

        Args:
            step_id: The step identifier
            data: Configuration data from the step

        Returns:
            Updated status
        """
        # Validate step exists
        step = self._get_step(step_id)
        if not step:
            raise ValueError(f"Unknown step: {step_id}")

        # Save config data if step has a config section
        if step.config_section and data:
            errors = config_manager.save(
                section=step.config_section,
                data=data,
                validate=True,
            )
            if errors:
                return {"status": "error", "errors": errors}

        # Update onboarding state
        state = config_manager.load_section("onboarding")
        completed_steps = state.get("completed_steps", [])

        if step_id not in completed_steps:
            completed_steps.append(step_id)

        # Find next step
        next_step = self._get_next_step(step_id)

        state.update({
            "completed_steps": completed_steps,
            "current_step": next_step.id if next_step else None,
        })

        config_manager.save("onboarding", state, validate=False)

        return {
            "status": "completed",
            "step_id": step_id,
            "next_step": next_step.id if next_step else None,
            "completed_steps": completed_steps,
        }

    async def run_preflight(self) -> PreflightResult:
        """
        Run preflight checks to verify all services are reachable.
        """
        result = PreflightResult()

        # Check database
        try:
            from sqlalchemy import text
            from sqlalchemy.ext.asyncio import create_async_engine

            db_config = config_manager.load_section("database")
            db_url = settings.DATABASE_URL or db_config.get("url", "")

            if db_url:
                engine = create_async_engine(db_url, pool_pre_ping=True)
                try:
                    async with engine.connect() as conn:
                        await conn.execute(text("SELECT 1"))
                    result.database = True
                finally:
                    await engine.dispose()
        except Exception as e:
            result.errors.append(f"Database: {e}")

        # Check Redis
        try:
            import redis.asyncio as redis

            redis_config = config_manager.load_section("redis")
            redis_url = settings.REDIS_URL or redis_config.get("url", "redis://localhost:6379/0")
            redis_password = settings.REDIS_PASSWORD or redis_config.get("password", "")

            r = redis.from_url(
                redis_url,
                password=redis_password or None,
                socket_timeout=5,
            )
            try:
                await r.ping()
                result.redis = True
            finally:
                await r.aclose()
        except Exception as e:
            result.errors.append(f"Redis: {e}")

        # Check AI API
        try:
            ai_config = config_manager.load_section("ai")
            router = ai_config.get("router", {})

            if settings.ROUTER_ENABLED:
                import httpx

                endpoint = settings.ROUTER_ENDPOINT or router.get("endpoint", "")
                if endpoint:
                    async with httpx.AsyncClient(timeout=5) as client:
                        resp = await client.get(f"{endpoint.rstrip('/')}/models")
                    if resp.status_code == 200:
                        result.ai_api = True
                    else:
                        result.errors.append(f"AI API: HTTP {resp.status_code}")
            else:
                # Direct API - just check if keys are set
                direct = ai_config.get("direct_api", {})
                has_key = (
                    direct.get("anthropic", {}).get("api_key")
                    or direct.get("openai", {}).get("api_key")
                )
                if has_key:
                    result.ai_api = True
                else:
                    result.errors.append("AI API: No API keys configured")
        except Exception as e:
            result.errors.append(f"AI API: {e}")

        # Check storage
        try:
            storage_config = config_manager.load_section("storage")
            data_dir = Path(storage_config.get("data_dir", "./data"))
            data_dir.mkdir(parents=True, exist_ok=True)

            # Test write access
            test_file = data_dir / ".write_test"
            test_file.write_text("test")
            test_file.unlink()

            result.storage = True
        except Exception as e:
            result.errors.append(f"Storage: {e}")

        return result

    def finalize(self) -> dict:
        """
        Finalize onboarding - mark as complete.
        """
        state = config_manager.load_section("onboarding")
        state.update({
            "completed": True,
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "current_step": None,
        })

        config_manager.save("onboarding", state, validate=False)

        logger.info("Onboarding completed successfully")
        return {"status": "completed", "completed_at": state["completed_at"]}

    def reset(self) -> dict:
        """Reset onboarding state (for re-running wizard)."""
        state = {
            "completed": False,
            "completed_at": None,
            "completed_steps": [],
            "current_step": "welcome",
        }
        config_manager.save("onboarding", state, validate=False)
        return {"status": "reset"}

    # ==================== Helpers ====================

    def _get_step(self, step_id: str) -> Optional[OnboardStep]:
        """Get a step by ID."""
        for step in self.STEPS:
            if step.id == step_id:
                return step
        return None

    def _get_next_step(self, current_step_id: str) -> Optional[OnboardStep]:
        """Get the next step after the current one."""
        for i, step in enumerate(self.STEPS):
            if step.id == current_step_id and i + 1 < len(self.STEPS):
                return self.STEPS[i + 1]
        return None


# Global singleton
onboard_manager = OnboardManager()
