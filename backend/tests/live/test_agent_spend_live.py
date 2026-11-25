"""Canlı LiteLLM'e karşı uçtan uca: harcama gerçekten müşterinin anahtarına yazılıyor mu?

Yerel yığın (make up) ve Ollama gerektirir: `make test-live`. Varsayılan koşuda atlanır.
Master key YALNIZCA testin kurulum adımında (portal-api rolünü taklit ederek anahtar
üretmek/silmek için) kullanılır; agent-service'e verilmez.
"""
import asyncio

import httpx
import pytest

from apps.agent_service.main import create_app
from hisar_core.config import CoreSettings
from modules.inference.adapters.toml_catalog import load

MEDIUM = load(CoreSettings().models_file, CoreSettings().model_backend).name("medium")   # models.toml

pytestmark = pytest.mark.live


async def test_spend_lands_on_caller_key(tenant_key):
    key, tenant_id, admin = tenant_key
    app = create_app()
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent", timeout=120) as agent,
    ):
        headers = {"Authorization": f"Bearer {key}"}
        body = {"model": MEDIUM, "messages": [{"role": "user", "content": "Tek kelime: merhaba"}],
                "max_tokens": 5}
        r = await agent.post("/v1/chat/completions", headers=headers, json=body)
        assert r.status_code == 200, r.text
        r = await agent.post("/v1/chat/completions", headers=headers, json={**body, "stream": True})
        assert r.status_code == 200
        assert b"data:" in r.content

    # LiteLLM harcama kayıtlarını toplu yazar; birkaç saniye bekle
    for _ in range(20):
        logs = (await admin.get("/spend/logs", params={"api_key": key})).json()
        if len(logs) >= 2:
            break
        await asyncio.sleep(1)
    assert len(logs) == 2
    assert {log["model_group"] for log in logs} == {MEDIUM}
    assert all(log["total_tokens"] > 0 for log in logs)
