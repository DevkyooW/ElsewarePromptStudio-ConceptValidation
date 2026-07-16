"""Elseware Prompt Studio - AI Service with Tiered Routing

Provides unified interface for AI calls with:
- 9router integration (model router)
- Direct API calls (fallback)
- Agent tool integration (complex tasks)
- Tiered model selection (cheap → balanced → premium)
"""

import asyncio
from enum import Enum
from typing import AsyncIterator, Optional
from dataclasses import dataclass

from ..core.config import settings
from .router_client import RouterClient
from .direct_client import DirectClient
from .agent_client import AgentClient


class TaskType(str, Enum):
    """Task types for model tier selection."""
    FORMAT_CHECK = "format_check"
    METADATA = "metadata"
    SIMPLE_TRANSLATION = "simple_translation"
    PROMPT_GENERATION = "prompt_generation"
    KNOWLEDGE_EXTRACT = "knowledge_extract"
    STYLE_REVIEW = "style_review"
    COMPLEX_REASONING = "complex_reasoning"
    MULTIMODAL = "multimodal"
    AGENT_WORKFLOW = "agent_workflow"


class ModelTier(str, Enum):
    """Model tiers for cost/quality balancing."""
    TIER_1 = "tier_1"  # Cheap/fast: Haiku / GPT-4o-mini
    TIER_2 = "tier_2"  # Balanced: Sonnet / GPT-4o
    TIER_3 = "tier_3"  # Premium: Opus / GPT-4o
    AGENT = "agent"     # Agent tools: Claude Code / mimo code


@dataclass
class AIRequest:
    """AI request with routing metadata."""
    prompt: str
    task_type: TaskType
    context_length: int = 0
    needs_multimodal: bool = False
    system_prompt: Optional[str] = None
    max_tokens: Optional[int] = None
    temperature: float = 0.7
    stream: bool = False


@dataclass
class AIResponse:
    """AI response with metadata."""
    content: str
    model: str
    tier: ModelTier
    input_tokens: int = 0
    output_tokens: int = 0
    cost_estimate: float = 0.0


class AIService:
    """Unified AI service with tiered routing."""

    def __init__(self):
        self.router = RouterClient() if settings.ROUTER_ENABLED else None
        self.direct = DirectClient()
        self.agent = AgentClient()

    def select_tier(self, request: AIRequest) -> ModelTier:
        """Select model tier based on task complexity."""
        # Agent tasks
        if request.task_type == TaskType.AGENT_WORKFLOW:
            return ModelTier.AGENT

        # Tier 1: Simple, fast, cheap
        if request.task_type in [
            TaskType.FORMAT_CHECK,
            TaskType.METADATA,
            TaskType.SIMPLE_TRANSLATION,
        ]:
            return ModelTier.TIER_1

        # Tier 3: Complex, multimodal, long context
        if (
            request.context_length > 100_000
            or request.needs_multimodal
            or request.task_type in [
                TaskType.COMPLEX_REASONING,
                TaskType.MULTIMODAL,
            ]
        ):
            return ModelTier.TIER_3

        # Tier 2: Default for standard tasks
        return ModelTier.TIER_2

    def get_tier_config(self, tier: ModelTier) -> dict:
        """Get model and token config for a tier."""
        configs = {
            ModelTier.TIER_1: {
                "model": settings.TIER_1_MODEL,
                "max_tokens": settings.TIER_1_MAX_TOKENS,
            },
            ModelTier.TIER_2: {
                "model": settings.TIER_2_MODEL,
                "max_tokens": settings.TIER_2_MAX_TOKENS,
            },
            ModelTier.TIER_3: {
                "model": settings.TIER_3_MODEL,
                "max_tokens": settings.TIER_3_MAX_TOKENS,
            },
        }
        return configs.get(tier, configs[ModelTier.TIER_2])

    async def generate(self, request: AIRequest) -> AIResponse:
        """Generate AI response with automatic tier selection and fallback."""
        tier = self.select_tier(request)
        tier_config = self.get_tier_config(tier)

        # Agent tasks use subprocess
        if tier == ModelTier.AGENT:
            content = await self.agent.run(
                prompt=request.prompt,
                tool=settings.AGENT_TOOL,
                timeout=settings.AGENT_TIMEOUT,
            )
            return AIResponse(
                content=content,
                model=settings.AGENT_TOOL,
                tier=tier,
            )

        # Try 9router first
        if self.router:
            try:
                response = await self.router.generate(
                    model=tier_config["model"],
                    messages=self._build_messages(request),
                    max_tokens=request.max_tokens or tier_config["max_tokens"],
                    temperature=request.temperature,
                    stream=False,
                )
                return AIResponse(
                    content=response["content"],
                    model=response.get("model", tier_config["model"]),
                    tier=tier,
                    input_tokens=response.get("input_tokens", 0),
                    output_tokens=response.get("output_tokens", 0),
                )
            except Exception as e:
                print(f"9router failed: {e}, falling back to direct API")

        # Fallback to direct API
        response = await self.direct.generate(
            model=tier_config["model"],
            messages=self._build_messages(request),
            max_tokens=request.max_tokens or tier_config["max_tokens"],
            temperature=request.temperature,
        )
        return AIResponse(
            content=response["content"],
            model=response.get("model", tier_config["model"]),
            tier=tier,
            input_tokens=response.get("input_tokens", 0),
            output_tokens=response.get("output_tokens", 0),
        )

    async def generate_stream(self, request: AIRequest) -> AsyncIterator[str]:
        """Generate AI response with streaming."""
        tier = self.select_tier(request)
        tier_config = self.get_tier_config(tier)

        # Agent tasks don't support streaming
        if tier == ModelTier.AGENT:
            content = await self.agent.run(
                prompt=request.prompt,
                tool=settings.AGENT_TOOL,
                timeout=settings.AGENT_TIMEOUT,
            )
            yield content
            return

        # Try 9router first
        if self.router:
            try:
                async for chunk in self.router.generate_stream(
                    model=tier_config["model"],
                    messages=self._build_messages(request),
                    max_tokens=request.max_tokens or tier_config["max_tokens"],
                    temperature=request.temperature,
                ):
                    yield chunk
                return
            except Exception as e:
                print(f"9router stream failed: {e}, falling back to direct API")

        # Fallback to direct API
        async for chunk in self.direct.generate_stream(
            model=tier_config["model"],
            messages=self._build_messages(request),
            max_tokens=request.max_tokens or tier_config["max_tokens"],
            temperature=request.temperature,
        ):
            yield chunk

    def _build_messages(self, request: AIRequest) -> list[dict]:
        """Build message list for API call."""
        messages = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})
        return messages


# Global service instance
ai_service = AIService()
