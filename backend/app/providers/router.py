from __future__ import annotations

from typing import Dict, List, Optional

from app.core.config import get_settings
from app.providers.base import BaseLLMProvider, OpenAICompatibleProvider

ROUTING_PROFILES: Dict[str, Dict[str, tuple[str, str]]] = {
    "low_cost": {
        "router": ("groq", "llama-3.3-70b-versatile"),
        "research": ("groq", "llama-3.3-70b-versatile"),
        "writer": ("groq", "llama-3.3-70b-versatile"),
        "editor": ("groq", "llama-3.3-70b-versatile"),
    },
    "balanced": {
        "router": ("groq", "llama-3.3-70b-versatile"),
        "research": ("groq", "llama-3.3-70b-versatile"),
        "writer": ("groq", "llama-3.3-70b-versatile"),
        "editor": ("openai", "gpt-4o-mini"),
    },
    "high_quality": {
        "router": ("openai", "gpt-4o-mini"),
        "research": ("openai", "gpt-4o"),
        "writer": ("anthropic", "claude-3-5-sonnet-latest"),
        "editor": ("openai", "gpt-4o"),
    },
}


class ProviderRegistry:
    def __init__(self) -> None:
        s = get_settings()
        self.providers: Dict[str, BaseLLMProvider] = {
            "groq": OpenAICompatibleProvider(
                name="groq",
                api_key=s.groq_api_key,
                endpoint="https://api.groq.com/openai/v1/chat/completions",
            ),
            "openai": OpenAICompatibleProvider(
                name="openai",
                api_key=s.openai_api_key,
                endpoint="https://api.openai.com/v1/chat/completions",
            ),
            "google": OpenAICompatibleProvider(
                name="google",
                api_key=s.google_api_key,
                endpoint="https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
            ),
            "anthropic": OpenAICompatibleProvider(
                name="anthropic",
                api_key=s.anthropic_api_key,
                endpoint="https://api.anthropic.com/v1/messages",
            ),
            "openrouter": OpenAICompatibleProvider(
                name="openrouter",
                api_key=s.openrouter_api_key,
                endpoint="https://openrouter.ai/api/v1/chat/completions",
            ),
            "ollama": OpenAICompatibleProvider(
                name="ollama",
                api_key="",
                endpoint=f"{s.ollama_base_url.rstrip('/')}/v1/chat/completions",
                require_key=False,
            ),
        }

    def get(self, name: str) -> BaseLLMProvider:
        if name not in self.providers:
            raise ValueError(f"Unknown AI provider: {name}")
        return self.providers[name]

    def resolve_for_task(
        self,
        task_role: str,
        quality_profile: str = "balanced",
        preferred_provider: Optional[str] = None,
        preferred_model: Optional[str] = None,
    ) -> tuple[BaseLLMProvider, str]:
        if preferred_provider and preferred_model:
            prov = self.get(preferred_provider)
            if prov.is_configured():
                return prov, preferred_model

        profile = ROUTING_PROFILES.get(quality_profile, ROUTING_PROFILES["balanced"])
        prov_name, model = profile.get(task_role, ("groq", get_settings().default_llm_model))
        prov = self.get(prov_name)
        if prov.is_configured():
            return prov, model

        # Fallback to any configured provider
        default_prov = self.get(get_settings().default_llm_provider)
        if default_prov.is_configured():
            return default_prov, get_settings().default_llm_model

        for p in self.providers.values():
            if p.name != "ollama" and p.is_configured():
                return p, get_settings().default_llm_model

        raise RuntimeError(
            "No AI provider credentials configured. Set GROQ_API_KEY, OPENAI_API_KEY, or another provider key."
        )

    def health_summary(self) -> List[Dict[str, object]]:
        return [p.health_check() for p in self.providers.values()]
