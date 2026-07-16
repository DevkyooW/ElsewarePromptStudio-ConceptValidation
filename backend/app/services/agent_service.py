"""
Elseware Prompt Studio - Claude Agent SDK Service

Schedules Claude Code agent sessions with:
- asyncio.Semaphore-based concurrency cap (max_concurrent_sessions)
- per-tenant working directory isolation
- result streaming + structured persistence
- cancellation and timeout
- audit logging

Concurrency model
-----------------
Each `ClaudeSDKClient()` instance spawns one `claude` CLI subprocess. We
use one client per active session. A shared asyncio.Semaphore caps the
number of in-flight subprocesses so the host machine stays within its
RAM budget (≈1 GiB / concurrent agent by default).

For N requests arriving at once:
- If N <= max_concurrent: all start immediately.
- If N >  max_concurrent: extra requests queue on the semaphore.

`asyncio.gather` is intentionally avoided in the request hot path so
that one slow session cannot block another from being scheduled.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, AsyncIterator, Optional

from ..core.config import settings

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Optional SDK import — keeps the module importable even when the SDK
# is not installed (so the rest of the app still starts in dev mode).
# ---------------------------------------------------------------------------
try:
    from claude_agent_sdk import (
        ClaudeAgentOptions,
        ClaudeSDKClient,
        AssistantMessage,
        ResultMessage,
        SystemMessage,
        TextBlock,
        ToolUseBlock,
        ToolResultBlock,
    )

    _SDK_AVAILABLE = True
except ImportError:  # pragma: no cover
    _SDK_AVAILABLE = False
    ClaudeAgentOptions = None  # type: ignore[assignment]
    ClaudeSDKClient = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Public data model
# ---------------------------------------------------------------------------
class SessionStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


@dataclass
class AgentMessage:
    role: str                       # "assistant" | "tool_use" | "tool_result" | "system"
    content: str
    tool_name: Optional[str] = None
    tool_input: Optional[dict[str, Any]] = None
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class AgentSession:
    session_id: str
    tenant_id: str                  # user/project identifier (for cwd isolation)
    prompt: str
    status: SessionStatus = SessionStatus.QUEUED
    model: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    duration_seconds: float = 0.0
    turn_count: int = 0
    messages: list[AgentMessage] = field(default_factory=list)
    result_text: str = ""
    error: Optional[str] = None
    cwd: str = ""
    system_prompt: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "session_id": self.session_id,
            "tenant_id": self.tenant_id,
            "status": self.status.value,
            "model": self.model,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration_seconds": round(self.duration_seconds, 3),
            "turn_count": self.turn_count,
            "message_count": len(self.messages),
            "result_text": self.result_text,
            "error": self.error,
            "cwd": self.cwd,
        }


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------
class AgentService:
    """
    Long-running agent host. Designed to be instantiated once at app
    startup and shared by all FastAPI request handlers.
    """

    def __init__(self) -> None:
        self.enabled: bool = settings.AGENT_SDK_ENABLED and _SDK_AVAILABLE
        self.max_concurrent: int = max(1, settings.AGENT_SDK_MAX_CONCURRENT)
        self.default_model: str = settings.AGENT_SDK_DEFAULT_MODEL
        self.max_turns: int = settings.AGENT_SDK_MAX_TURNS
        self.timeout_seconds: int = settings.AGENT_SDK_PER_SESSION_TIMEOUT
        self.cwd_root: Path = Path(settings.AGENT_SDK_CWD_ROOT).resolve()
        self.isolated: bool = settings.AGENT_SDK_ISOLATED
        self.permission_mode: str = settings.AGENT_SDK_PERMISSION_MODE
        self.allowed_tools: list[str] = settings.AGENT_SDK_ALLOWED_TOOLS

        self._semaphore: Optional[asyncio.Semaphore] = None
        self._sessions: dict[str, AgentSession] = {}
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._lock = asyncio.Lock()
        self._audit_log_path = Path(settings.DATA_DIR) / "agent_audit.log"

        if not _SDK_AVAILABLE:
            logger.warning(
                "claude-agent-sdk is not installed; /api/agent/* will return 503"
            )

    # ---------------- lifecycle ----------------
    async def start(self) -> None:
        """Initialize semaphore + directories. Idempotent."""
        if not self.enabled:
            return
        self._semaphore = asyncio.Semaphore(self.max_concurrent)
        self.cwd_root.mkdir(parents=True, exist_ok=True)
        self._audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        logger.info(
            "AgentService started (max_concurrent=%d, isolated=%s, cwd=%s)",
            self.max_concurrent,
            self.isolated,
            self.cwd_root,
        )

    async def stop(self) -> None:
        """Cancel all running sessions on shutdown."""
        for tid, task in list(self._tasks.items()):
            if not task.done():
                task.cancel()
                logger.info("Cancelled agent task %s on shutdown", tid)
        if self._tasks:
            await asyncio.gather(*self._tasks.values(), return_exceptions=True)

    # ---------------- submission ----------------
    async def submit(
        self,
        *,
        prompt: str,
        tenant_id: str,
        system_prompt: str = "",
        model: Optional[str] = None,
        extra_allowed_tools: Optional[list[str]] = None,
    ) -> AgentSession:
        """
        Queue a new agent session. Returns immediately with a session_id
        while the actual SDK run proceeds in the background.
        """
        if not self.enabled:
            raise RuntimeError(
                "Agent SDK is disabled. Set AGENT_SDK_ENABLED=true in config/ai.yaml"
                " and `pip install claude-agent-sdk`."
            )

        if not prompt or not prompt.strip():
            raise ValueError("prompt must not be empty")

        session = AgentSession(
            session_id=f"agt_{uuid.uuid4().hex[:16]}",
            tenant_id=tenant_id,
            prompt=prompt,
            model=model or self.default_model,
            system_prompt=system_prompt,
        )
        session.cwd = str(self._ensure_tenant_dir(tenant_id))

        async with self._lock:
            self._sessions[session.session_id] = session
            self._tasks[session.session_id] = asyncio.create_task(
                self._run_session(session, extra_allowed_tools or []),
                name=f"agent-{session.session_id}",
            )

        logger.info(
            "Queued agent session %s (tenant=%s, model=%s, queue_depth=%d)",
            session.session_id,
            tenant_id,
            session.model,
            sum(1 for s in self._sessions.values() if s.status == SessionStatus.QUEUED),
        )
        return session

    # ---------------- queries ----------------
    def get(self, session_id: str) -> Optional[AgentSession]:
        return self._sessions.get(session_id)

    def list_sessions(self, tenant_id: Optional[str] = None, limit: int = 50) -> list[dict]:
        sessions = list(self._sessions.values())
        if tenant_id is not None:
            sessions = [s for s in sessions if s.tenant_id == tenant_id]
        sessions.sort(key=lambda s: s.created_at, reverse=True)
        return [s.to_dict() for s in sessions[:limit]]

    def stats(self) -> dict[str, Any]:
        by_status: dict[str, int] = {}
        for s in self._sessions.values():
            by_status[s.status.value] = by_status.get(s.status.value, 0) + 1
        return {
            "enabled": self.enabled,
            "sdk_available": _SDK_AVAILABLE,
            "max_concurrent": self.max_concurrent,
            "in_flight": sum(1 for s in self._sessions.values() if s.status == SessionStatus.RUNNING),
            "queued": sum(1 for s in self._sessions.values() if s.status == SessionStatus.QUEUED),
            "by_status": by_status,
            "total_sessions": len(self._sessions),
        }

    async def cancel(self, session_id: str) -> bool:
        task = self._tasks.get(session_id)
        session = self._sessions.get(session_id)
        if task is None or session is None:
            return False
        if not task.done():
            task.cancel()
        session.status = SessionStatus.CANCELLED
        session.finished_at = datetime.now(timezone.utc).isoformat()
        logger.info("Cancelled agent session %s", session_id)
        return True

    # ---------------- internal ----------------
    def _ensure_tenant_dir(self, tenant_id: str) -> Path:
        safe_id = "".join(c if c.isalnum() or c in "-_." else "_" for c in tenant_id)
        d = self.cwd_root / safe_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    async def _run_session(
        self,
        session: AgentSession,
        extra_tools: list[str],
    ) -> None:
        assert self._semaphore is not None
        start_ts = time.monotonic()
        session.status = SessionStatus.RUNNING
        session.started_at = datetime.now(timezone.utc).isoformat()

        try:
            async with self._semaphore:
                try:
                    await asyncio.wait_for(
                        self._drive(session, extra_tools),
                        timeout=self.timeout_seconds,
                    )
                except asyncio.TimeoutError:
                    session.status = SessionStatus.TIMEOUT
                    session.error = f"Timed out after {self.timeout_seconds}s"
                    logger.warning("Agent session %s timed out", session.session_id)
                except asyncio.CancelledError:
                    session.status = SessionStatus.CANCELLED
                    raise
                except Exception as e:  # noqa: BLE001
                    session.status = SessionStatus.FAILED
                    session.error = f"{type(e).__name__}: {e}"
                    logger.exception("Agent session %s failed", session.session_id)
                else:
                    if session.status == SessionStatus.RUNNING:
                        session.status = SessionStatus.COMPLETED
        finally:
            session.finished_at = datetime.now(timezone.utc).isoformat()
            session.duration_seconds = time.monotonic() - start_ts
            self._audit(session)

    async def _drive(self, session: AgentSession, extra_tools: list[str]) -> None:
        """Run the SDK client and translate messages into our session model."""
        assert ClaudeSDKClient is not None
        assert ClaudeAgentOptions is not None

        options_dict: dict[str, Any] = {
            "model": session.model,
            "cwd": session.cwd,
            "max_turns": self.max_turns,
            "allowed_tools": list(set(self.allowed_tools + extra_tools)),
            "permission_mode": self.permission_mode,
            "system_prompt": session.system_prompt or None,
        }
        if self.isolated:
            # Multi-tenant isolation: don't read shared filesystem settings
            # or auto-memory. Each session sees only its own cwd.
            options_dict["setting_sources"] = []
            options_dict["env"] = {
                "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
            }
        # Drop None entries — the SDK rejects them.
        options_dict = {k: v for k, v in options_dict.items() if v is not None}

        options = ClaudeAgentOptions(**options_dict)

        async with ClaudeSDKClient(options=options) as client:
            await client.query(session.prompt)
            async for message in client.receive_response():
                self._absorb_message(session, message)

    def _absorb_message(self, session: AgentSession, message: Any) -> None:
        try:
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        session.messages.append(
                            AgentMessage(role="assistant", content=block.text)
                        )
                    elif isinstance(block, ToolUseBlock):
                        session.messages.append(
                            AgentMessage(
                                role="tool_use",
                                content="",
                                tool_name=block.name,
                                tool_input=block.input,
                            )
                        )
                session.turn_count += 1
            elif isinstance(message, SystemMessage):
                # system init / hook responses etc — keep but compact
                session.messages.append(
                    AgentMessage(role="system", content=json.dumps(message.data, default=str)[:2000])
                )
            elif isinstance(message, ResultMessage):
                # The SDK's final result. .result may be a string or a list of blocks.
                result = message.result
                if isinstance(result, str):
                    session.result_text = result
                else:
                    parts: list[str] = []
                    for block in result or []:
                        if isinstance(block, TextBlock):
                            parts.append(block.text)
                    session.result_text = "\n".join(parts)
            elif message.__class__.__name__ == "ToolResultMessage":
                # Defensive — newer SDK versions expose tool results separately
                content = getattr(message, "content", "")
                if isinstance(content, str):
                    session.messages.append(
                        AgentMessage(role="tool_result", content=content[:2000])
                    )
        except Exception as e:  # noqa: BLE001
            # Never let one malformed message kill the whole run.
            logger.warning("Failed to absorb SDK message: %s", e)

    def _audit(self, session: AgentSession) -> None:
        try:
            entry = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "session_id": session.session_id,
                "tenant_id": session.tenant_id,
                "model": session.model,
                "status": session.status.value,
                "turn_count": session.turn_count,
                "duration_s": round(session.duration_seconds, 3),
                "messages": len(session.messages),
                "error": session.error,
            }
            with self._audit_log_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception as e:  # noqa: BLE001
            logger.warning("Failed to write agent audit log: %s", e)


# ---------------------------------------------------------------------------
# Module-level singleton (initialized in main.py startup)
# ---------------------------------------------------------------------------
agent_service: AgentService = AgentService()
