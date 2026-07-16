"""
Agent SDK endpoints — submit, poll, list, cancel, stream.

Mounted under /api/agent by main.py.
"""

import asyncio
import json
import logging
import time
from collections import deque
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from ..core.auth import get_current_user
from ..schemas.agent import (
    AgentCancelResponse,
    AgentListResponse,
    AgentSessionDetail,
    AgentSessionOut,
    AgentStatsResponse,
    AgentStreamEvent,
    AgentSubmitRequest,
    AgentSubmitResponse,
)
from ..services.agent_service import SessionStatus, agent_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/agent", tags=["agent"])


# ---------------------------------------------------------------------------
# Lightweight in-process rate limit (20 submissions / minute / user).
# Avoids the slowapi-Redis coupling for this single hot path.
# ---------------------------------------------------------------------------
_submit_log: dict[str, deque[float]] = {}
_SUBMIT_LIMIT = 20
_SUBMIT_WINDOW = 60.0


async def _rl_submit(request: Request, current_user=Depends(get_current_user)):
    user_id = (
        getattr(current_user, "sub", None)
        or getattr(current_user, "user_id", None)
        or (request.client.host if request.client else "anon")
    )
    now = time.monotonic()
    bucket = _submit_log.setdefault(user_id, deque())
    cutoff = now - _SUBMIT_WINDOW
    while bucket and bucket[0] < cutoff:
        bucket.popleft()
    if len(bucket) >= _SUBMIT_LIMIT:
        raise HTTPException(
            status_code=429,
            detail="Too many agent submissions; slow down.",
        )
    bucket.append(now)


def _require_enabled() -> None:
    if not agent_service.enabled:
        raise HTTPException(
            status_code=503,
            detail=(
                "Claude Agent SDK is not enabled. "
                "Install with `pip install claude-agent-sdk` and set "
                "AGENT_SDK_ENABLED=true in config/ai.yaml, then restart."
            ),
        )


@router.post("/sessions", response_model=AgentSubmitResponse)
async def submit_session(
    payload: AgentSubmitRequest,
    current_user=Depends(get_current_user),
    _rl: None = Depends(_rl_submit),
):
    """
    Submit a new agent session.

    The request is queued (asyncio.Semaphore inside `agent_service`). If
    `max_concurrent_sessions` agents are already running, the new request
    waits until one finishes. Returns immediately with `session_id` and a
    polling endpoint (`GET /sessions/{id}`) plus an SSE stream.
    """
    _require_enabled()

    tenant_id = payload.tenant_id or current_user.user_id
    if not tenant_id:
        raise HTTPException(status_code=400, detail="tenant_id is required")

    try:
        session = await agent_service.submit(
            prompt=payload.prompt,
            tenant_id=tenant_id,
            system_prompt=payload.system_prompt,
            model=payload.model,
            extra_allowed_tools=payload.extra_allowed_tools,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    queued_pos = sum(
        1 for s in agent_service._sessions.values()  # noqa: SLF001
        if s.status == SessionStatus.QUEUED and s.created_at <= session.created_at
    )
    return AgentSubmitResponse(
        session_id=session.session_id,
        status=session.status.value,
        queued_position=queued_pos,
    )


@router.get("/sessions/{session_id}", response_model=AgentSessionDetail)
async def get_session(
    session_id: str,
    current_user=Depends(get_current_user),
):
    """Fetch full session detail including all messages."""
    session = agent_service.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="session not found")
    if session.tenant_id != current_user.user_id and not current_user.is_admin():
        raise HTTPException(status_code=403, detail="forbidden")

    return AgentSessionDetail(
        session_id=session.session_id,
        tenant_id=session.tenant_id,
        status=session.status.value,
        model=session.model,
        created_at=session.created_at,
        started_at=session.started_at,
        finished_at=session.finished_at,
        duration_seconds=session.duration_seconds,
        turn_count=session.turn_count,
        message_count=len(session.messages),
        result_text=session.result_text,
        error=session.error,
        cwd=session.cwd,
        messages=[
            {
                "role": m.role,
                "content": m.content,
                "tool_name": m.tool_name,
                "tool_input": m.tool_input,
                "timestamp": m.timestamp,
            }
            for m in session.messages
        ],
        prompt=session.prompt,
        system_prompt=session.system_prompt,
    )


@router.get("/sessions", response_model=AgentListResponse)
async def list_sessions(
    tenant: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    current_user=Depends(get_current_user),
):
    """List recent sessions. If `tenant` is omitted, scopes to the caller."""
    if tenant is None:
        tenant = current_user.user_id
    if tenant != current_user.user_id and not current_user.is_admin():
        raise HTTPException(status_code=403, detail="forbidden")

    items = agent_service.list_sessions(tenant_id=tenant, limit=limit)
    return AgentListResponse(
        sessions=[AgentSessionOut(**i) for i in items],
        total=len(items),
    )


@router.delete("/sessions/{session_id}", response_model=AgentCancelResponse)
async def cancel_session(
    session_id: str,
    current_user=Depends(get_current_user),
):
    session = agent_service.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="session not found")
    if session.tenant_id != current_user.user_id and not current_user.is_admin():
        raise HTTPException(status_code=403, detail="forbidden")

    ok = await agent_service.cancel(session_id)
    return AgentCancelResponse(session_id=session_id, cancelled=ok)


@router.get("/stats", response_model=AgentStatsResponse)
async def stats(current_user=Depends(get_current_user)):
    """Scheduler stats — how many sessions running / queued / by status."""
    s = agent_service.stats()
    return AgentStatsResponse(**s)


@router.get("/sessions/{session_id}/stream")
async def stream_session(
    session_id: str,
    current_user=Depends(get_current_user),
):
    """
    NDJSON stream of the session. Polls the in-memory session every 500ms
    and emits one JSON object per line until the session reaches a
    terminal state (completed / failed / cancelled / timeout).
    """
    _require_enabled()
    session = agent_service.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="session not found")
    if session.tenant_id != current_user.user_id and not current_user.is_admin():
        raise HTTPException(status_code=403, detail="forbidden")

    terminal = {
        SessionStatus.COMPLETED,
        SessionStatus.FAILED,
        SessionStatus.CANCELLED,
        SessionStatus.TIMEOUT,
    }

    async def event_gen():
        last_emitted_count = 0
        last_status = None
        # If already terminal, send final state immediately then stop.
        while True:
            current = agent_service.get(session_id)
            if current is None:
                yield _sse({"status": "missing", "done": True, "error": "session vanished"})
                return

            # New messages since last emit
            new_messages = current.messages[last_emitted_count:]
            for msg in new_messages:
                yield _sse(
                    AgentStreamEvent(
                        session_id=session_id,
                        status=current.status.value,
                        turn=current.turn_count,
                        role=msg.role,
                        content=msg.content,
                        tool_name=msg.tool_name,
                        tool_input=msg.tool_input,
                    ).model_dump()
                )
            last_emitted_count = len(current.messages)

            if current.status != last_status:
                yield _sse(
                    AgentStreamEvent(
                        session_id=session_id,
                        status=current.status.value,
                        turn=current.turn_count,
                        done=current.status in terminal,
                        result_text=current.result_text,
                        error=current.error,
                    ).model_dump()
                )
                last_status = current.status

            if current.status in terminal:
                return

            await asyncio.sleep(0.5)

    return StreamingResponse(event_gen(), media_type="application/x-ndjson")


def _sse(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False) + "\n"
