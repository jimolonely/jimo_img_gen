"""模型工厂：通过 provider 名切换文本模型实现。"""

from __future__ import annotations

from ..config import Settings
from .base import DeepSeekModel, OpenAICompatibleModel, TextModel, TextModelError, extract_json
from .mock import MockModel

__all__ = [
    "TextModel",
    "TextModelError",
    "DeepSeekModel",
    "OpenAICompatibleModel",
    "MockModel",
    "extract_json",
    "build_model",
    "available_providers",
]

_REGISTRY = {
    "deepseek": DeepSeekModel,
    "openai_compatible": OpenAICompatibleModel,
    "mock": MockModel,
}


def available_providers() -> list[str]:
    return sorted(_REGISTRY)


def build_model(settings: Settings, provider: str | None = None) -> TextModel:
    provider = (provider or settings.provider or "deepseek").lower()
    if provider in {"deepseek", "openai", "openai-compatible", "openai_compatible"}:
        key = "openai_compatible" if provider.startswith("openai") else "deepseek"
        return _REGISTRY[key](
            api_key=settings.api_key,
            base_url=settings.base_url,
            model=settings.model,
            timeout=settings.timeout,
        )
    if provider == "mock":
        return MockModel()
    raise TextModelError(f"未知的文本模型 provider: {provider}，可选 {available_providers()}")
