"""Elseware Prompt Studio - 9router Client

Connects to 9router for model routing, format translation, and token saving.
9router provides OpenAI-compatible endpoint.
"""

import httpx
from typing import AsyncIterator, Optional
from ..core.config import settings


class RouterClient:
    """Client for 9router model router."""

    def __init__(self):
        self.endpoint = settings.ROUTER_ENDPOINT
        self.api_key = settings.ROUTER_API_KEY or "dummy-key"
        self.client = httpx.AsyncClient(timeout=120.0)

    async def generate(
        self,
        model: str,
        messages: list[dict],
        max_tokens: int = 4096,
        temperature: float = 0.7,
        stream: bool = False,
    ) -> dict:
        """Generate via 9router (OpenAI-compatible endpoint)."""
        response = await self.client.post(
            f"{self.endpoint}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "stream": stream,
            },
        )
        response.raise_for_status()
        data = response.json()

        # Extract content from OpenAI-compatible response
        choice = data["choices"][0]
        return {
            "content": choice["message"]["content"],
            "model": data.get("model", model),
            "input_tokens": data.get("usage", {}).get("prompt_tokens", 0),
            "output_tokens": data.get("usage", {}).get("completion_tokens", 0),
        }

    async def generate_stream(
        self,
        model: str,
        messages: list[dict],
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        """Generate via 9router with streaming."""
        async with self.client.stream(
            "POST",
            f"{self.endpoint}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "stream": True,
            },
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    data = line[6:]
                    if data == "[DONE]":
                        break
                    try:
                        import json
                        chunk = json.loads(data)
                        delta = chunk["choices"][0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            yield content
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue

    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
