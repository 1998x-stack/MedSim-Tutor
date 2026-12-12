"""Offline unit tests; model HTTP calls are explicitly mocked."""

import httpx
import pytest
from fastapi.testclient import TestClient

from medsim.config import Settings
from medsim.main import create_app
from medsim.providers import HTTPModelProvider, ProviderError


def test_live():
    with TestClient(create_app(Settings())) as client:
        assert client.get("/health/live").json() == {"status": "alive"}


def test_secret_url():
    settings = Settings(postgres_password="p@ss:/word")
    assert settings.database_url.password == "p@ss:/word"
    assert "p@ss:/word" not in repr(settings)


@pytest.mark.parametrize("provider,base,path,payload", [
    ("ollama", "http://model", "/api/chat", {"message": {"content": "ok"}}),
    ("openai_compatible", "http://model/v1", "/v1/chat/completions",
     {"choices": [{"message": {"content": "ok"}}]}),
])
async def test_completion(provider, base, path, payload):
    def handler(request):
        assert request.url.path == path
        return httpx.Response(200, json=payload)
    settings = Settings(llm_provider=provider, llm_base_url=base)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        assert await HTTPModelProvider(settings, client).complete("test") == "ok"


@pytest.mark.parametrize("status,payload", [(503, {}), (200, {}), (200, []), (200, {"message": {"content": ""}})])
async def test_invalid_completion(status, payload):
    transport = httpx.MockTransport(lambda _: httpx.Response(status, json=payload))
    async with httpx.AsyncClient(transport=transport) as client:
        with pytest.raises(ProviderError):
            await HTTPModelProvider(Settings(llm_provider="ollama"), client).complete("test")


async def test_readiness_requires_exact_model():
    transport = httpx.MockTransport(
        lambda _: httpx.Response(200, json={"models": [{"name": "different"}]})
    )
    async with httpx.AsyncClient(transport=transport) as client:
        assert not await HTTPModelProvider(Settings(llm_provider="ollama"), client).ready()


def test_not_ready_returns_503(monkeypatch):
    monkeypatch.setattr("medsim.main.database_ready", lambda _: False)

    async def model_ready(self):
        return False

    monkeypatch.setattr(HTTPModelProvider, "ready", model_ready)
    with TestClient(create_app(Settings())) as client:
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json()["status"] == "not_ready"


@pytest.mark.parametrize("models", [None, {}, "invalid", 123, [None], [{"name": "wrong"}]])
async def test_malformed_model_listing(models):
    transport = httpx.MockTransport(lambda _: httpx.Response(200, json={"models": models}))
    async with httpx.AsyncClient(transport=transport) as client:
        provider = HTTPModelProvider(Settings(llm_provider="ollama"), client)
        assert not await provider.ready()


async def test_health_uses_separate_timeout():
    settings = Settings(llm_provider="ollama", llm_health_timeout_seconds=2)

    def handler(request):
        assert request.extensions["timeout"]["read"] == 2
        return httpx.Response(200, json={"models": [{"name": settings.llm_model}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        assert await HTTPModelProvider(settings, client).ready()


async def test_provider_timeout_is_sanitized():
    def handler(request):
        raise httpx.ReadTimeout("sensitive upstream details", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = HTTPModelProvider(Settings(llm_provider="ollama"), client)
        assert not await provider.ready()
        with pytest.raises(ProviderError, match="^model request failed$"):
            await provider.complete("test")
