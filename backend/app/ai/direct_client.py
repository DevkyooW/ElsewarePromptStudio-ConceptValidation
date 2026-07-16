"""Elseware Prompt Studio - Direct API Client

Direct API calls to Anthropic and OpenAI as fallback when 9router is unavailable.
Supports both Anthropic-compatible and OpenAI-compatible protocols.
"""

from typing import AsyncIterator, Optional
from ..core.config import settings


class DirectClient:
    """Direct API client for Anthropic and OpenAI."""

    def __init__(self):
        self._anthropic_client = None
        self._openai_client = None

    @property
    def anthropic(self):
        """Lazy-init Anthropic client."""
        if self._anthropic_client is None:
            import anthropic
            self._anthropic_client = anthropic.AsyncAnthropic(
                api_key=settings.ANTHROPIC_API_KEY,
                base_url=settings.ANTHROPIC_BASE_URL,
            )
        return self._anthropic_client

    @property
    def openai(self):
        """Lazy-init OpenAI client."""
        if self._openai_client is None:
            import openai
            self._openai_client = openai.AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
            )
        return self._openai_client

    def _is_anthropic_model(self, model: str) -> bool:
        """Check if model is Anthropic (Claude) model."""
        return "claude" in model.lower()

    async def generate(
        self,
        model: str,
        messages: list[dict],
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> dict:
        """Generate via direct API call."""
        if self._is_anthropic_model(model):
            return await self._generate_anthropic(model, messages, max_tokens, temperature)
        else:
            return await self._generate_openai(model, messages, max_tokens, temperature)

    async def generate_stream(
        self,
        model: str,
        messages: list[dict],
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        """Generate via direct API call with streaming."""
        if self._is_anthropic_model(model):
            async for chunk in self._stream_anthropic(model, messages, max_tokens, temperature):
                yield chunk
        else:
            async for chunk in self._stream_openai(model, messages, max_tokens, temperature):
                yield chunk

    async def _generate_anthropic(
        self, model: str, messages: list[dict], max_tokens: int, temperature: float
    ) -> dict:
        """Generate via Anthropic API."""
        # Extract system prompt if present
        system_prompt = None
        user_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_prompt = msg["content"]
            else:
                user_messages.append(msg)

        kwargs = {
            "model": model,
            "messages": user_messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if system_prompt:
            kwargs["system"] = system_prompt

        response = await self.anthropic.messages.create(**kwargs)

        return {
            "content": response.content[0].text,
            "model": response.model,
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        }

    async def _generate_openai(
        self, model: str, messages: list[dict], max_tokens: int, temperature: float
    ) -> dict:
        """Generate via OpenAI API."""
        response = await self.openai.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
        )

        return {
            "content": response.choices[0].message.content,
            "model": response.model,
            "input_tokens": response.usage.prompt_tokens,
            "output_tokens": response.usage.completion_tokens,
        }

    async def _stream_anthropic(
        self, model: str, messages: list[dict], max_tokens: int, temperature: float
    ) -> AsyncIterator[str]:
        """Stream via Anthropic API."""
        system_prompt = None
        user_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_prompt = msg["content"]
            else:
                user_messages.append(msg)

        kwargs = {
            "model": model,
            "messages": user_messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if system_prompt:
            kwargs["system"] = system_prompt

        async with self.anthropic.messages.stream(**kwargs) as stream:
            async for text in stream.text_stream:
                yield text

    async def _stream_openai(
        self, model: str, messages: list[dict], max_tokens: int, temperature: float
    ) -> AsyncIterator[str]:
        """Stream via OpenAI API."""
        stream = await self.openai.chat.completions.create(
            model=model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            stream=True,
        )

        async for chunk in stream:
            content = chunk.choices[0].delta.content
            if content:
                yield content

    async def close(self):
        """Close API clients."""
        if self._anthropic_client:
            await self._anthropic_client.close()
        if self._openai_client:
            await self._openai_client.close()
