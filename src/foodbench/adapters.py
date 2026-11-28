"""Live adapters for the two common chat API styles.

OpenAI uses Chat Completions (the style most OpenAI-compatible servers expose);
Anthropic uses the Messages API. Both SDKs are optional and imported only when
the adapter is constructed, so the offline tests never need either package.
"""

from __future__ import annotations

import os
from typing import Any

from .harness import ModelAdapter


def _openai_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict):
                parts.append(str(part.get("text", "")))
            else:
                parts.append(str(getattr(part, "text", "")))
        return "".join(parts)
    return ""


def _anthropic_text(content: Any) -> str:
    parts = []
    for block in content or []:
        if isinstance(block, dict):
            if block.get("type") == "text":
                parts.append(str(block.get("text", "")))
        elif getattr(block, "type", None) == "text":
            parts.append(str(getattr(block, "text", "")))
    return "".join(parts)


class OpenAIAdapter(ModelAdapter):
    """OpenAI Chat Completions adapter, also usable with compatible base URLs."""

    def __init__(
        self,
        model: str,
        *,
        client: Any | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
    ):
        self.model = model
        if client is None:
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise RuntimeError(
                    "OpenAI adapter needs the optional dependency: "
                    "uv sync --extra openai"
                ) from exc
            if not api_key and not os.getenv("OPENAI_API_KEY"):
                raise RuntimeError(
                    "Set OPENAI_API_KEY (or pass api_key) before using the OpenAI adapter"
                )
            kwargs = {}
            if api_key:
                kwargs["api_key"] = api_key
            if base_url:
                kwargs["base_url"] = base_url
            client = OpenAI(**kwargs)
        self.client = client

    def generate(self, prompt: str) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
        )
        try:
            message = response.choices[0].message
            content = message.content
        except (AttributeError, IndexError, TypeError) as exc:
            raise ValueError("OpenAI response contained no message") from exc
        text = _openai_text(content)
        if text.strip():
            return text
        refusal = getattr(message, "refusal", None)
        if refusal:
            raise ValueError(f"OpenAI refused the request: {refusal}")
        raise ValueError("OpenAI response contained no text")


class AnthropicAdapter(ModelAdapter):
    """Anthropic Messages API adapter."""

    def __init__(
        self,
        model: str,
        *,
        client: Any | None = None,
        api_key: str | None = None,
        auth_token: str | None = None,
        base_url: str | None = None,
        max_tokens: int = 16000,
    ):
        if api_key and auth_token:
            raise ValueError("pass api_key or auth_token, not both")
        self.model = model
        self.max_tokens = max_tokens
        if client is None:
            try:
                from anthropic import Anthropic
            except ImportError as exc:
                raise RuntimeError(
                    "Anthropic adapter needs the optional dependency: "
                    "uv sync --extra anthropic"
                ) from exc
            kwargs = {}
            if api_key:
                kwargs["api_key"] = api_key
            if auth_token:
                kwargs["auth_token"] = auth_token
            if base_url:
                kwargs["base_url"] = base_url
            client = Anthropic(**kwargs)
        self.client = client

    def generate(self, prompt: str) -> str:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        stop_reason = getattr(response, "stop_reason", None)
        if stop_reason == "refusal":
            details = getattr(response, "stop_details", None)
            if isinstance(details, dict):
                category = details.get("category")
            else:
                category = getattr(details, "category", None)
            raise ValueError(f"Anthropic refused the request (category={category})")
        if stop_reason == "max_tokens":
            raise ValueError(f"Anthropic response hit max_tokens={self.max_tokens}")

        text = _anthropic_text(getattr(response, "content", None))
        if text.strip():
            return text
        raise ValueError("Anthropic response contained no text")
