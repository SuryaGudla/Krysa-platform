import json
from typing import AsyncGenerator, List

import httpx

from app.core.config import settings
from app.core.llm.base import LLMProvider


# --- OpenAI ---

class OpenAIProvider(LLMProvider):
    name = "openai"

    @property
    def default_model(self) -> str:
        return settings.openai_model

    def is_configured(self) -> bool:
        return bool(settings.openai_api_key)

    async def stream(
        self, messages: List[dict], model: str | None = None, **kwargs
    ) -> AsyncGenerator[str, None]:
        url = f"{settings.openai_base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.openai_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model or self.default_model,
            "messages": messages,
            "stream": True,
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream("POST", url, json=payload, headers=headers) as response:
                if response.status_code != 200:
                    error = await response.aread()
                    yield f"data: {json.dumps({'content': f'Error from OpenAI: {error.decode()}'})}\n\n"
                    yield "data: [DONE]\n\n"
                    return
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    if data_str == "[DONE]":
                        yield "data: [DONE]\n\n"
                        return
                    try:
                        data = json.loads(data_str)
                        delta = data.get("choices", [{}])[0].get("delta", {})
                        if "content" in delta and delta["content"]:
                            yield f"data: {json.dumps({'content': delta['content']})}\n\n"
                    except json.JSONDecodeError:
                        continue
        yield "data: [DONE]\n\n"


# --- Anthropic Claude ---

class AnthropicProvider(LLMProvider):
    name = "anthropic"

    @property
    def default_model(self) -> str:
        return settings.anthropic_model

    def is_configured(self) -> bool:
        return bool(settings.anthropic_api_key)

    async def stream(
        self, messages: List[dict], model: str | None = None, **kwargs
    ) -> AsyncGenerator[str, None]:
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": settings.anthropic_api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }

        # Anthropic uses a different message format - extract system message
        system_content = ""
        chat_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_content = msg["content"]
            else:
                chat_messages.append({"role": msg["role"], "content": msg["content"]})

        payload = {
            "model": model or self.default_model,
            "max_tokens": 4096,
            "stream": True,
            "messages": chat_messages,
        }
        if system_content:
            payload["system"] = system_content

        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream("POST", url, json=payload, headers=headers) as response:
                if response.status_code != 200:
                    error = await response.aread()
                    yield f"data: {json.dumps({'content': f'Error from Anthropic: {error.decode()}'})}\n\n"
                    yield "data: [DONE]\n\n"
                    return
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    try:
                        data = json.loads(data_str)
                        event_type = data.get("type", "")
                        if event_type == "content_block_delta":
                            delta = data.get("delta", {})
                            if delta.get("type") == "text_delta" and delta.get("text"):
                                yield f"data: {json.dumps({'content': delta['text']})}\n\n"
                        elif event_type == "message_stop":
                            yield "data: [DONE]\n\n"
                            return
                    except json.JSONDecodeError:
                        continue
        yield "data: [DONE]\n\n"


# --- Google Gemini ---

class GeminiProvider(LLMProvider):
    name = "gemini"

    @property
    def default_model(self) -> str:
        return settings.gemini_model

    def is_configured(self) -> bool:
        return bool(settings.gemini_api_key)

    async def stream(
        self, messages: List[dict], model: str | None = None, **kwargs
    ) -> AsyncGenerator[str, None]:
        model_name = model or self.default_model
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:streamGenerateContent?alt=sse&key={settings.gemini_api_key}"

        # Convert OpenAI-style messages to Gemini format
        system_instruction = ""
        contents = []
        for msg in messages:
            if msg["role"] == "system":
                system_instruction = msg["content"]
            else:
                role = "user" if msg["role"] == "user" else "model"
                contents.append({"role": role, "parts": [{"text": msg["content"]}]})

        payload: dict = {"contents": contents}
        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream("POST", url, json=payload) as response:
                if response.status_code != 200:
                    error = await response.aread()
                    yield f"data: {json.dumps({'content': f'Error from Gemini: {error.decode()}'})}\n\n"
                    yield "data: [DONE]\n\n"
                    return
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    try:
                        data = json.loads(data_str)
                        candidates = data.get("candidates", [])
                        if candidates:
                            parts = candidates[0].get("content", {}).get("parts", [])
                            for part in parts:
                                if "text" in part and part["text"]:
                                    yield f"data: {json.dumps({'content': part['text']})}\n\n"
                    except json.JSONDecodeError:
                        continue
        yield "data: [DONE]\n\n"


# --- Ollama ---

class OllamaProvider(LLMProvider):
    name = "ollama"

    @property
    def default_model(self) -> str:
        return settings.ollama_model

    def is_configured(self) -> bool:
        return bool(settings.ollama_base_url)

    async def stream(
        self, messages: List[dict], model: str | None = None, **kwargs
    ) -> AsyncGenerator[str, None]:
        url = f"{settings.ollama_base_url}/api/chat"
        payload = {
            "model": model or self.default_model,
            "messages": messages,
            "stream": True,
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                async with client.stream("POST", url, json=payload) as response:
                    if response.status_code != 200:
                        error = await response.aread()
                        yield f"data: {json.dumps({'content': f'Error from Ollama: {error.decode()}'})}\n\n"
                        yield "data: [DONE]\n\n"
                        return
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        try:
                            data = json.loads(line)
                            if "message" in data and "content" in data["message"]:
                                chunk = data["message"]["content"]
                                if chunk:
                                    yield f"data: {json.dumps({'content': chunk})}\n\n"
                            if data.get("done"):
                                break
                        except json.JSONDecodeError:
                            continue
            except httpx.ConnectError:
                yield f"data: {json.dumps({'content': 'Error: Cannot connect to Ollama. Is it running on ' + settings.ollama_base_url + '?'})}\n\n"
        yield "data: [DONE]\n\n"


# --- OpenRouter ---

class OpenRouterProvider(LLMProvider):
    name = "openrouter"

    @property
    def default_model(self) -> str:
        return settings.openrouter_model

    def is_configured(self) -> bool:
        return bool(settings.openrouter_api_key)

    async def stream(
        self, messages: List[dict], model: str | None = None, **kwargs
    ) -> AsyncGenerator[str, None]:
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://krysa.ai",
            "X-Title": "Krysa AI",
        }
        payload = {
            "model": model or self.default_model,
            "messages": messages,
            "stream": True,
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream("POST", url, json=payload, headers=headers) as response:
                if response.status_code != 200:
                    error = await response.aread()
                    yield f"data: {json.dumps({'content': f'Error from OpenRouter: {error.decode()}'})}\n\n"
                    yield "data: [DONE]\n\n"
                    return
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    if data_str == "[DONE]":
                        yield "data: [DONE]\n\n"
                        return
                    try:
                        data = json.loads(data_str)
                        delta = data.get("choices", [{}])[0].get("delta", {})
                        if "content" in delta and delta["content"]:
                            yield f"data: {json.dumps({'content': delta['content']})}\n\n"
                    except json.JSONDecodeError:
                        continue
        yield "data: [DONE]\n\n"


# --- Azure OpenAI ---

class AzureOpenAIProvider(LLMProvider):
    name = "azure"

    @property
    def default_model(self) -> str:
        return settings.azure_openai_deployment

    def is_configured(self) -> bool:
        return bool(settings.azure_openai_api_key and settings.azure_openai_endpoint)

    async def stream(
        self, messages: List[dict], model: str | None = None, **kwargs
    ) -> AsyncGenerator[str, None]:
        deployment = model or settings.azure_openai_deployment
        url = (
            f"{settings.azure_openai_endpoint}/openai/deployments/{deployment}"
            f"/chat/completions?api-version={settings.azure_openai_api_version}"
        )
        headers = {
            "api-key": settings.azure_openai_api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "messages": messages,
            "stream": True,
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream("POST", url, json=payload, headers=headers) as response:
                if response.status_code != 200:
                    error = await response.aread()
                    yield f"data: {json.dumps({'content': f'Error from Azure OpenAI: {error.decode()}'})}\n\n"
                    yield "data: [DONE]\n\n"
                    return
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    if data_str == "[DONE]":
                        yield "data: [DONE]\n\n"
                        return
                    try:
                        data = json.loads(data_str)
                        delta = data.get("choices", [{}])[0].get("delta", {})
                        if "content" in delta and delta["content"]:
                            yield f"data: {json.dumps({'content': delta['content']})}\n\n"
                    except json.JSONDecodeError:
                        continue
        yield "data: [DONE]\n\n"


# --- Custom API Endpoint ---

class CustomProvider(LLMProvider):
    name = "custom"

    @property
    def default_model(self) -> str:
        return settings.custom_api_model

    def is_configured(self) -> bool:
        return bool(settings.custom_api_base_url)

    async def stream(
        self, messages: List[dict], model: str | None = None, **kwargs
    ) -> AsyncGenerator[str, None]:
        """
        Custom provider assumes OpenAI-compatible API format.
        Configure CUSTOM_API_BASE_URL, CUSTOM_API_KEY, and CUSTOM_API_MODEL.
        """
        url = f"{settings.custom_api_base_url}/chat/completions"
        headers: dict = {"Content-Type": "application/json"}
        if settings.custom_api_key:
            headers["Authorization"] = f"Bearer {settings.custom_api_key}"

        payload = {
            "model": model or self.default_model,
            "messages": messages,
            "stream": True,
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream("POST", url, json=payload, headers=headers) as response:
                if response.status_code != 200:
                    error = await response.aread()
                    yield f"data: {json.dumps({'content': f'Error from custom API: {error.decode()}'})}\n\n"
                    yield "data: [DONE]\n\n"
                    return
                async for line in response.aiter_lines():
                    if not line or not line.startswith("data: "):
                        continue
                    data_str = line[6:]
                    if data_str == "[DONE]":
                        yield "data: [DONE]\n\n"
                        return
                    try:
                        data = json.loads(data_str)
                        delta = data.get("choices", [{}])[0].get("delta", {})
                        if "content" in delta and delta["content"]:
                            yield f"data: {json.dumps({'content': delta['content']})}\n\n"
                    except json.JSONDecodeError:
                        continue
        yield "data: [DONE]\n\n"


# --- Registry ---

ALL_PROVIDERS: List[LLMProvider] = [
    OpenAIProvider(),
    AnthropicProvider(),
    GeminiProvider(),
    OllamaProvider(),
    OpenRouterProvider(),
    AzureOpenAIProvider(),
    CustomProvider(),
]

# Provider name -> provider instance
_PROVIDER_MAP = {p.name: p for p in ALL_PROVIDERS}

# Models available per provider (commonly used ones)
PROVIDER_MODELS = {
    "openai": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-3.5-turbo", "o1", "o1-mini"],
    "anthropic": ["claude-sonnet-4-20250514", "claude-3-5-sonnet-20241022", "claude-3-5-haiku-20241022", "claude-3-opus-20240229"],
    "gemini": ["gemini-2.0-flash", "gemini-2.0-flash-lite", "gemini-1.5-pro", "gemini-1.5-flash"],
    "ollama": ["qwen2.5:7b", "llama3.1:8b", "mistral:7b", "codellama:7b", "deepseek-coder:6.7b"],
    "openrouter": ["google/gemma-4-31b-it:free", "nvidia/nemotron-3-ultra-550b-a55b:free", "openai/gpt-oss-120b:free", "openai/gpt-oss-20b:free", "nvidia/nemotron-3-super-120b-a12b:free"],
    "azure": [],  # Deployment names are user-specific
    "custom": [],  # Model names are user-specific
}


def get_provider(name: str | None = None) -> LLMProvider:
    """Get a provider by name, falling back to the configured default."""
    provider_name = name or settings.default_provider
    provider = _PROVIDER_MAP.get(provider_name)
    if not provider:
        raise ValueError(f"Unknown provider: {provider_name}. Available: {list(_PROVIDER_MAP.keys())}")
    if not provider.is_configured():
        raise ValueError(
            f"Provider '{provider_name}' is not configured. "
            f"Please set the required environment variables."
        )
    return provider


def get_available_providers() -> List[dict]:
    """Return list of providers with their configuration status."""
    result = []
    for p in ALL_PROVIDERS:
        result.append({
            "name": p.name,
            "configured": p.is_configured(),
            "default_model": p.default_model if p.is_configured() else None,
            "models": PROVIDER_MODELS.get(p.name, []),
        })
    return result
