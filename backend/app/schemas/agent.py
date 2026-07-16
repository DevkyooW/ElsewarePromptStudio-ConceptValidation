"""
Pydantic schemas for the Claude Agent SDK endpoints.
"""

from typing import Optional
from pydantic import BaseModel, Field, field_validator


class AgentSubmitRequest(BaseModel):
    """Submit a new agent session."""

    prompt: str = Field(min_length=1, max_length=200_000)
    tenant_id: Optional[str] = Field(
        default=None,
        description="Logical tenant for cwd isolation. Defaults to the calling user's id.",
        max_length=128,
    )
    system_prompt: str = Field(default="", max_length=32_000)
    model: Optional[str] = Field(
        default=None,
        max_length=128,
        description="Override the default model for this session.",
    )
    extra_allowed_tools: list[str] = Field(default_factory=list)

    @field_validator("prompt", "system_prompt")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip()


class AgentSubmitResponse(BaseModel):
    session_id: str
    status: str
    queued_position: int


class AgentMessageOut(BaseModel):
    role: str
    content: str
    tool_name: Optional[str] = None
    tool_input: Optional[dict] = None
    timestamp: str


class AgentSessionOut(BaseModel):
    session_id: str
    tenant_id: str
    status: str
    model: str
    created_at: str
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    duration_seconds: float
    turn_count: int
    message_count: int
    result_text: str
    error: Optional[str] = None
    cwd: str


class AgentSessionDetail(AgentSessionOut):
    messages: list[AgentMessageOut]
    prompt: str
    system_prompt: str


class AgentListResponse(BaseModel):
    sessions: list[AgentSessionOut]
    total: int


class AgentStatsResponse(BaseModel):
    enabled: bool
    sdk_available: bool
    max_concurrent: int
    in_flight: int
    queued: int
    by_status: dict[str, int]
    total_sessions: int


class AgentCancelResponse(BaseModel):
    session_id: str
    cancelled: bool


class AgentStreamEvent(BaseModel):
    """Server-sent event payload (NDJSON / SSE-friendly)."""

    session_id: str
    status: str
    turn: int = 0
    role: str = ""
    content: str = ""
    tool_name: Optional[str] = None
    tool_input: Optional[dict] = None
    done: bool = False
    result_text: str = ""
    error: Optional[str] = None
