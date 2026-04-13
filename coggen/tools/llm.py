"""
LLM client abstraction built on LiteLLM.

Provides AIClient for direct LLM calls (sync & async with retry)
and exposes the ADK-compatible LiteLlm model wrapper.
"""

import os
import time
import random
import asyncio
import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass

from litellm import acompletion, completion
from google.adk.models.lite_llm import LiteLlm

from coggen.config import (
    HIGH_CONTEXT_MODEL,
    WRITING_MODEL,
    MINI_MODEL,
    REASONING_MODEL,
    CODE_MODEL,
    TEMPERATURE,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# ADK-compatible model instance
# ---------------------------------------------------------------------------
MODEL = LiteLlm(model=HIGH_CONTEXT_MODEL)


@dataclass
class LLMResult:
    content: str


class AIClient:
    """Unified LLM client with retry logic, compatible with both sync and async usage."""

    def __init__(self, model: str = None):
        self.model = model or HIGH_CONTEXT_MODEL

    # -- sync -----------------------------------------------------------------

    def invoke(self, message: list, **kwargs) -> LLMResult:
        messages = self._format_messages(message)
        content = self._completion(messages=messages, model=self.model, **kwargs)
        return LLMResult(content=content)

    def generate_completion(self, messages: list, model: str = None, **kwargs) -> str:
        return self._with_retry(self._completion, messages, model, **kwargs)

    # -- async ----------------------------------------------------------------

    async def generate_completion_async(
        self, messages: list, model: str = None, **kwargs
    ) -> str:
        return await self._with_retry_async(
            self._acompletion, messages, model, **kwargs
        )

    # -- internals ------------------------------------------------------------

    def _completion(
        self,
        messages: list,
        model: str = None,
        temperature: float = None,
        **kwargs,
    ) -> str:
        model = model or self.model
        temperature = temperature if temperature is not None else TEMPERATURE
        call_kwargs: Dict[str, Any] = {"model": model, "messages": messages, **kwargs}
        if not self._skip_temperature(model):
            call_kwargs["temperature"] = temperature
        response = completion(**call_kwargs)
        return self._extract(response)

    async def _acompletion(
        self,
        messages: list,
        model: str = None,
        temperature: float = None,
        **kwargs,
    ) -> str:
        model = model or self.model
        temperature = temperature if temperature is not None else TEMPERATURE
        call_kwargs: Dict[str, Any] = {"model": model, "messages": messages, **kwargs}
        if not self._skip_temperature(model):
            call_kwargs["temperature"] = temperature
        response = await acompletion(**call_kwargs)
        return self._extract(response)

    @staticmethod
    def _skip_temperature(model: str) -> bool:
        return "gpt-5" in model.lower()

    @staticmethod
    def _extract(response) -> str:
        content = response.choices[0].message.content
        if content is None:
            raise RuntimeError(f"LLM returned empty content: {response}")
        return content

    def _with_retry(self, fn, messages, model, *, max_retries=3, **kwargs) -> str:
        model = model or self.model
        last_err = None
        for attempt in range(1, max_retries + 1):
            try:
                return fn(messages=messages, model=model, **kwargs)
            except Exception as e:
                last_err = e
                logger.warning("Attempt %d/%d failed: %s", attempt, max_retries, e)
                if "filtered" in str(e):
                    return "response was filtered"
                if "rate limit" in str(e).lower() or "429" in str(e):
                    time.sleep(random.uniform(3, 7))
        raise RuntimeError(f"All {max_retries} attempts failed: {last_err}")

    async def _with_retry_async(
        self, fn, messages, model, *, max_retries=3, **kwargs
    ) -> str:
        model = model or self.model
        last_err = None
        for attempt in range(1, max_retries + 1):
            try:
                return await fn(messages=messages, model=model, **kwargs)
            except Exception as e:
                last_err = e
                logger.warning("Attempt %d/%d failed: %s", attempt, max_retries, e)
                if "filtered" in str(e):
                    return "response was filtered"
                if "rate limit" in str(e).lower() or "429" in str(e):
                    await asyncio.sleep(random.uniform(3, 7))
        raise RuntimeError(f"All {max_retries} attempts failed: {last_err}")

    @staticmethod
    def _format_messages(messages) -> List[Dict[str, str]]:
        role_map = {"human": "user", "ai": "assistant"}
        formatted = []
        for msg in messages:
            if isinstance(msg, dict):
                role, content = msg["role"], msg["content"]
            elif isinstance(msg, (list, tuple)) and len(msg) == 2:
                role, content = msg
            elif hasattr(msg, "role") and hasattr(msg, "content"):
                role, content = msg.role, msg.content
            else:
                role, content = "user", str(msg)
            formatted.append(
                {"role": role_map.get(role, role), "content": content}
            )
        return formatted


def get_llm_client() -> AIClient:
    """Convenience factory."""
    return AIClient()
