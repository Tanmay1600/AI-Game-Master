"""OpenAI-compatible HTTP client for local Ollama / llama.cpp chat completions."""

import re
import time
from dataclasses import dataclass

import httpx

from game_master.config import Settings

_THINK_BLOCK_RE = re.compile(r"<think>.*?(?:</think>|$)", re.DOTALL)


class LLMError(Exception):
    """Raised when the LLM endpoint is unavailable, times out, or returns an HTTP error."""


@dataclass(frozen=True)
class LLMResponse:
    """Structured response from a single LLM chat completion call."""

    raw_content: str
    content: str
    elapsed_ms: float


def strip_thinking(text: str) -> str:
    """Remove Qwen3 <think>...</think> blocks from model output."""
    return _THINK_BLOCK_RE.sub("", text).strip()


class LLMClient:
    """Minimal OpenAI-compatible chat-completions client with strict timeouts."""

    def __init__(self, settings: Settings, http_client: httpx.Client | None = None) -> None:
        self._base_url = settings.llm_base_url.rstrip("/")
        self._model = settings.llm_model
        self._api_key = settings.llm_api_key
        self._timeout = settings.llm_timeout_seconds
        self._http_client = http_client

    def chat_completion(
        self,
        messages: list[dict[str, str]],
        temperature: float = 0.2,
        max_tokens: int = 512,
        json_mode: bool = False,
    ) -> LLMResponse:
        """Send a chat completion request and return cleaned content + timing."""
        url = f"{self._base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}
        if self._api_key and self._api_key.lower() != "none":
            headers["Authorization"] = f"Bearer {self._api_key}"

        payload: dict = {
            "model": self._model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        start = time.perf_counter()
        try:
            if self._http_client is not None:
                resp = self._http_client.post(
                    url, json=payload, headers=headers, timeout=self._timeout
                )
            else:
                with httpx.Client(timeout=self._timeout) as client:
                    resp = client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise LLMError(f"Model request timed out after {self._timeout}s") from exc
        except httpx.HTTPError as exc:
            raise LLMError(f"Model server unavailable: {exc}") from exc

        elapsed_ms = round((time.perf_counter() - start) * 1000, 2)

        if resp.status_code >= 400:
            raise LLMError(f"Model server returned HTTP {resp.status_code}")

        try:
            data = resp.json()
            raw_content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"Unexpected response format from model server: {exc}") from exc

        if not isinstance(raw_content, str):
            raise LLMError("Model response content is not a string")

        return LLMResponse(
            raw_content=raw_content,
            content=strip_thinking(raw_content),
            elapsed_ms=elapsed_ms,
        )
