"""Canlı LiteLLM'e karşı uçtan uca: harcama gerçekten müşterinin anahtarına yazılıyor mu?

Yerel yığın (make up) ve Ollama gerektirir: `make test-live`. Varsayılan koşuda atlanır.
Master key YALNIZCA testin kurulum adımında (portal-api rolünü taklit ederek anahtar
üretmek/silmek için) kullanılır; agent-service'e verilmez.
"""
import asyncio
import os
import uuid

import httpx
import pytest

from agent_service.main import create_app
from hisar_core.config import get_settings

from .db_helpers import drop_tenant, owner_exec
from hisar_core.config import CoreSettings
from hisar_core.models import load

MEDIUM = load(CoreSettings().models_file, CoreSettings().model_backend).name("medium")   # models.toml

pytestmark = pytest.mark.live


def _master_key() -> str:
    from dotenv import dotenv_values  # pydantic-settings bağımlılığı

    from hisar_core.config import ENV_FILE

    return os.environ.get("LITELLM_MASTER_KEY") or dotenv_values(ENV_FILE).get("LITELLM_MASTER_KEY", "")


@pytest.fixture
async def tenant_key():
    base, master = get_settings().litellm_base_url, _master_key()
    tenant_id = str(uuid.uuid4())
    async with httpx.AsyncClient(base_url=base, headers={"Authorization": f"Bearer {master}"}) as admin:
        try:
            r = await admin.post("/team/new", json={"team_alias": f"harcama-{tenant_id[:8]}",
                                                    "metadata": {"tenant_id": tenant_id}})
        except httpx.ConnectError:
            pytest.skip("LiteLLM yerelde çalışmıyor (make up)")
        r.raise_for_status()
        team_id = r.json()["team_id"]
        # Z9: anahtar kiracının takımına bağlı olmalı; agent-service takımı kiracıyla eşler
        r = await admin.post("/key/generate", json={
            "team_id": team_id, "key_alias": f"test-0.3-{tenant_id[:8]}", "max_budget": 1,
            "metadata": {"tenant_id": tenant_id},
        })
        r.raise_for_status()
        key = r.json()["key"]
        await owner_exec(uuid.UUID(tenant_id), "INSERT INTO tenants (id, name, slug, status, litellm_team_id) "
                         "VALUES (:t, 'Harcama', :s, 'active', :team)",
                         {"s": f"harcama-{tenant_id[:8]}", "team": team_id})
        yield key, tenant_id, admin
        await admin.post("/key/delete", json={"keys": [key]})
        await admin.post("/team/delete", json={"team_ids": [team_id]})
        await drop_tenant(uuid.UUID(tenant_id))


async def test_spend_lands_on_caller_key(tenant_key):
    key, tenant_id, admin = tenant_key
    app = create_app()
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent",
                                     timeout=120) as agent:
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
