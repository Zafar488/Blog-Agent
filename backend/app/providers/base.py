from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, AsyncIterator, Dict, List, Optional, Type, TypeVar

import httpx
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass
class ProviderUsage:
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0


@dataclass
class ProviderResponse:
    content: str
    usage: ProviderUsage


MODEL_PRICING_PER_1M: Dict[str, tuple[float, float]] = {
    "llama-3.3-70b-versatile": (0.59, 0.79),
    "qwen/qwen3.6-27b": (0.20, 0.60),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gemini-2.5-flash": (0.15, 0.60),
    "claude-3-5-sonnet-latest": (3.00, 15.00),
    "ollama": (0.0, 0.0),
}


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    in_price, out_price = MODEL_PRICING_PER_1M.get(model, (0.50, 1.50))
    return round((input_tokens / 1_000_000) * in_price + (output_tokens / 1_000_000) * out_price, 6)


class BaseLLMProvider:
    name: str = "base"

    def __init__(self, api_key: str = "", base_url: str = "", timeout_seconds: float = 60.0) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.timeout_seconds = timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.api_key)

    def health_check(self) -> Dict[str, Any]:
        return {"provider": self.name, "configured": self.is_configured()}

    def generate(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float = 0.5,
        max_tokens: int = 2048,
    ) -> ProviderResponse:
        raise NotImplementedError

    def generate_structured(
        self,
        messages: List[Dict[str, str]],
        schema: Type[T],
        model: str,
        temperature: float = 0.2,
    ) -> tuple[T, ProviderUsage]:
        schema_json = json.dumps(schema.model_json_schema())
        augmented = list(messages)
        augmented.append(
            {
                "role": "system",
                "content": (
                    "Return ONLY valid JSON matching this JSON Schema (no markdown fences):\n"
                    f"{schema_json}"
                ),
            }
        )
        resp = self.generate(augmented, model=model, temperature=temperature, max_tokens=4096)
        raw = resp.content.strip()
        if raw.startswith("```"):
            raw = raw.strip("`")
            if raw.startswith("json"):
                raw = raw[4:].strip()
        parsed = schema.model_validate_json(raw)
        return parsed, resp.usage


class OpenAICompatibleProvider(BaseLLMProvider):
    """Supports Groq, OpenAI, OpenRouter, and Ollama OpenAI-compatible chat endpoints."""

    def __init__(
        self,
        name: str,
        api_key: str,
        endpoint: str,
        timeout_seconds: float = 60.0,
        require_key: bool = True,
    ) -> None:
        super().__init__(api_key=api_key, base_url=endpoint, timeout_seconds=timeout_seconds)
        self.name = name
        self.require_key = require_key

    def is_configured(self) -> bool:
        return True if not self.require_key else bool(self.api_key)

    def generate(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float = 0.5,
        max_tokens: int = 2048,
    ) -> ProviderResponse:
        if self.require_key and not self.api_key:
            raise RuntimeError(f"{self.name.upper()} API key is not configured.")

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        last_err: Optional[Exception] = None
        for attempt in range(3):
            t0 = time.perf_counter()
            try:
                resp = httpx.post(
                    self.base_url,
                    headers=headers,
                    json=payload,
                    timeout=self.timeout_seconds,
                )
                if resp.status_code == 429 and attempt < 2:
                    time.sleep(0.5 * (2**attempt))
                    continue
                resp.raise_for_status()
                data = resp.json()
                text = data["choices"][0]["message"]["content"]
                usage_raw = data.get("usage") or {}
                in_tok = int(usage_raw.get("prompt_tokens") or 0)
                out_tok = int(usage_raw.get("completion_tokens") or 0)
                latency = int((time.perf_counter() - t0) * 1000)
                return ProviderResponse(
                    content=text,
                    usage=ProviderUsage(
                        provider=self.name,
                        model=model,
                        input_tokens=in_tok,
                        output_tokens=out_tok,
                        cost_usd=estimate_cost_usd(model, in_tok, out_tok),
                        latency_ms=latency,
                    ),
                )
            except Exception as exc:
                last_err = exc
                if attempt < 2:
                    time.sleep(0.4 * (2**attempt))
        raise RuntimeError(f"{self.name} generation failed after bounded retries: {last_err}")
