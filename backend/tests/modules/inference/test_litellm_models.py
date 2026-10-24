"""LiteLLMModels (ADR-030 eki): veritabanındaki hisar- modelleri istenen listeye eşitler; başkasına dokunmaz."""
import json

import httpx
import pytest

from hisar_core.errors import AppError
from modules.inference.adapters.litellm_models import LiteLLMModels


def _entry(name, cost):
    return {"model_name": name, "litellm_params": {"model": "ollama_chat/x", "input_cost_per_token": cost},
            "model_info": {"id": f"hisar-{name}"}}


async def test_sync_creates_updates_and_deletes_only_managed_db_models():
    calls = []
    existing = [
        {"model_name": "hisar-a", "model_info": {"id": "hisar-hisar-a", "db_model": True}},
        {"model_name": "hisar-eski", "model_info": {"id": "hisar-hisar-eski", "db_model": True}},
        {"model_name": "elle", "model_info": {"id": "baska-1", "db_model": True}},          # elle eklenmiş
        {"model_name": "hisar-b", "model_info": {"id": "hisar-hisar-b", "db_model": False}},      # yapılandırmada
    ]

    def handler(r):
        calls.append((r.method, r.url.path, json.loads(r.content) if r.content else None))
        if r.url.path == "/v2/model/info":
            return httpx.Response(200, json={"data": existing})
        return httpx.Response(200, json={})

    gw = LiteLLMModels(httpx.AsyncClient(transport=httpx.MockTransport(handler)), base_url="http://l",
                       master_key="mk")
    assert await gw.apply([_entry("hisar-a", 5e-5), _entry("hisar-b", 1e-6)]) == (1, 1, 1)
    writes = [(m, p) for m, p, _ in calls if p != "/v2/model/info"]
    assert writes == [("PATCH", "/model/hisar-hisar-a/update"), ("POST", "/model/new"), ("POST", "/model/delete")]
    assert calls[1][2]["litellm_params"]["input_cost_per_token"] == 5e-5
    assert calls[3][2] == {"id": "hisar-hisar-eski"}


async def test_gateway_error_is_reported():
    gw = LiteLLMModels(httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(500))),
                       base_url="http://l", master_key="mk")
    with pytest.raises(AppError, match="gateway"):
        await gw.apply([_entry("hisar-a", 1.0)])


async def test_reconcile_removes_foreign_and_skips_unchanged():
    """H18 K2: uzlaştırıcı katalog dışı her modeli siler; parmak izi aynı olan modeli yeniden yazmaz."""
    from modules.inference.adapters.litellm_models import FINGERPRINT, _fingerprinted
    same = _fingerprinted(_entry("hisar-a", 5e-5))["model_info"][FINGERPRINT]
    existing = [
        {"model_name": "hisar-a", "model_info": {"id": "hisar-hisar-a", "db_model": True, FINGERPRINT: same}},
        {"model_name": "hisar-b", "model_info": {"id": "hisar-hisar-b", "db_model": True, FINGERPRINT: "eski"}},
        {"model_name": "hisar-eski", "model_info": {"id": "hisar-hisar-eski", "db_model": True}},
        {"model_name": "gpt-4o", "model_info": {"id": "elle-1", "db_model": True}},           # ana anahtarla eklendi
    ]
    calls = []

    def handler(r):
        calls.append((r.method, r.url.path))
        return httpx.Response(200, json={"data": existing} if r.url.path == "/v2/model/info" else {})

    gw = LiteLLMModels(httpx.AsyncClient(transport=httpx.MockTransport(handler)), base_url="http://l",
                       master_key="mk")
    desired = [_entry("hisar-a", 5e-5), _entry("hisar-b", 1e-6), _entry("hisar-c", 1e-6)]
    changes = await gw._converge(desired, prune_foreign=True, skip_unchanged=True)
    assert [(c.action, c.model) for c in changes] == [
        ("updated", "hisar-b"), ("created", "hisar-c"), ("removed_foreign", "gpt-4o"), ("removed_stale", "hisar-eski")]
    assert ("PATCH", "/model/hisar-hisar-a/update") not in calls                      # değişmeyen yazılmaz
    # fiyat eşitlemesi (apply) katalog dışı modele dokunmaz
    calls.clear()
    await gw.apply(desired)
    assert ("POST", "/model/delete") in calls and len([c for c in calls if c == ("POST", "/model/delete")]) == 1
