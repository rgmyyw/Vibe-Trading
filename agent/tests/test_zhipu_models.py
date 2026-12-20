"""Zhipu's picker offers the models still served instead of retired aliases."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest

from src.providers.discovery import LLMProviderOption, _list_provider_models

CURRENT = ["glm-5.4", "glm-5.3", "glm-5.3-flash"]
# The live /models endpoint still advertises retired IDs; they answer as aliases
# of a newer model (glm-5.1 is served by glm-5.3).
RETIRED = ["glm-4.5", "glm-4.6", "glm-5", "glm-5.1", "glm-5.2", "glm-5.3-flashx"]
ENDPOINT = "https://open.bigmodel.cn/api/paas/v4"
PROVIDERS = ["zhipu", "glm"]


def _provider(name: str) -> LLMProviderOption:
    catalog = Path(__file__).resolve().parents[1] / "src/providers/llm_providers.json"
    return LLMProviderOption(
        **next(p for p in json.loads(catalog.read_text(encoding="utf-8")) if p["name"] == name)
    )


def _live_model_list(monkeypatch) -> list[str]:
    """Serve the full historical model list in-process and record every request URL."""
    seen: list[str] = []

    def respond(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, json={"data": [{"id": model} for model in RETIRED + CURRENT]})

    client_type = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: client_type(transport=httpx.MockTransport(respond), **kwargs),
    )
    return seen


@pytest.mark.parametrize("name", PROVIDERS)
def test_catalog_offers_the_current_models(name: str) -> None:
    provider = _provider(name)
    assert provider.default_model == "glm-5.4"
    assert provider.model_options == CURRENT


@pytest.mark.parametrize("name", PROVIDERS)
@pytest.mark.parametrize("base_url", [ENDPOINT, ENDPOINT + "/"])
def test_official_endpoint_picker_skips_live_discovery(monkeypatch, name: str, base_url: str) -> None:
    seen = _live_model_list(monkeypatch)
    result = asyncio.run(_list_provider_models(_provider(name), base_url=base_url, api_key="test-key"))
    assert result.models == CURRENT
    assert result.source == "default"
    assert seen == []


def test_custom_gateway_model_discovery_is_preserved(monkeypatch) -> None:
    seen = _live_model_list(monkeypatch)
    result = asyncio.run(
        _list_provider_models(_provider("zhipu"), base_url="https://gateway.example/v1", api_key="test-key")
    )
    assert seen == ["https://gateway.example/v1/models"]
    assert result.source == "provider"
    assert set(RETIRED + CURRENT) <= set(result.models)
