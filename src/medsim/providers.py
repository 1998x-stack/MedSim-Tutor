"""Provider boundary for configurable model backends."""

from typing import Protocol

import httpx

from medsim.config import Settings


class ProviderError(RuntimeError):
    """Sanitized model service failure."""


class LLMProvider(Protocol):
    """Text completion interface; streaming will be added in P3."""

    async def complete(self, prompt: str) -> str:
        """Return nonempty completion or raise ProviderError."""
        ...

    async def ready(self) -> bool:
        """Check configured model availability."""
        ...


class HTTPModelProvider:
    """Ollama native or OpenAI-compatible HTTP transport."""

    def __init__(self, settings: Settings, client: httpx.AsyncClient):
        self.settings = settings
        self.client = client

    @property
    def _native(self) -> bool:
        return self.settings.llm_provider == "ollama"

    async def _request(
        self, method: str, path: str, *, timeout: float | None = None, **kwargs: object
    ) -> dict:
        key = self.settings.llm_api_key.get_secret_value()
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        try:
            response = await self.client.request(
                method, self.settings.llm_base_url.rstrip("/") + path,
                headers=headers, timeout=timeout or self.settings.llm_timeout_seconds, **kwargs,
            )
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise TypeError("invalid payload")
            return payload
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            # 不泄露供应商响应、密钥或用户输入。
            raise ProviderError("model request failed") from exc

    async def ready(self) -> bool:
        """Require configured model to appear in model listing."""
        try:
            path = "/api/tags" if self._native else "/models"
            payload = await self._request(
                "GET", path, timeout=self.settings.llm_health_timeout_seconds
            )
            items = payload.get("models" if self._native else "data")
            key = "name" if self._native else "id"
            if not isinstance(items, list):
                return False
            return any(
                isinstance(item, dict) and item.get(key) == self.settings.llm_model
                for item in items
            )
        except ProviderError:
            return False

    async def complete(self, prompt: str) -> str:
        """Perform one non-streaming request with strict result validation."""
        body = {
            "model": self.settings.llm_model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        }
        if self._native:
            body["think"] = False
            body["options"] = {"num_predict": 128}
            path = "/api/chat"
        else:
            body["max_tokens"] = 128
            path = "/chat/completions"
        payload = await self._request("POST", path, json=body)
        try:
            text = (
                payload["message"]["content"] if self._native
                else payload["choices"][0]["message"]["content"]
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("invalid model response") from exc
        if not isinstance(text, str) or not text.strip():
            raise ProviderError("empty model response")
        return text.strip()


    async def complete_structured(self, system: str, user: str, schema: dict) -> str:
        """Separate system and untrusted data; require a completed structured response."""
        body = {
            "model": self.settings.llm_model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "stream": False,
        }
        if self._native:
            body["think"] = False
            body["format"] = schema
            body["options"] = {"num_predict": self.settings.rag_max_output_tokens,
                               "temperature": 0, "num_ctx": 8192}
            path = "/api/chat"
        else:
            body["max_tokens"] = self.settings.rag_max_output_tokens
            body["temperature"] = 0
            body["response_format"] = {"type": "json_schema", "json_schema": {
                "name": "evidence_selection", "strict": True, "schema": schema,
            }}
            path = "/chat/completions"
        payload = await self._request("POST", path, json=body)
        try:
            if self._native:
                if payload.get("done") is not True or payload.get("done_reason") != "stop":
                    raise ProviderError("incomplete structured response")
                value = payload["message"]["content"]
            else:
                choice = payload["choices"][0]
                if choice.get("finish_reason") != "stop":
                    raise ProviderError("incomplete structured response")
                value = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("invalid structured response") from exc
        if not isinstance(value, str) or not value.strip() or len(value) > 4096:
            raise ProviderError("invalid structured response")
        return value.strip()
