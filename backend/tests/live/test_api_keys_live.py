"""1.1.5 + security Z8/Z9, gerçek LiteLLM'e karşı:

portal'dan (çalışan konteyner) anahtar → doğrudan LiteLLM ve agent-service (süreç içi, uygulama veritabanı
kullanıcısıyla) üzerinden çalışır → askıya alma (ops-api CLI) doğrudan LiteLLM çağrısını ANINDA keser → geri alma →
silme.
"""
import re

import httpx
import pytest

from apps.agent_service.main import create_app as create_agent
from hisar_core.config import CoreSettings
from modules.inference.adapters.toml_catalog import load

from .conftest import PASSWORD, ops_cli
from .keycloak_helpers import browser_login, portal_client

MEDIUM = load(CoreSettings().models_file, CoreSettings().model_backend).name("medium")   # models.toml

pytestmark = pytest.mark.live
CSRF = {"X-Hisar-CSRF": "1"}
BODY = {"model": MEDIUM, "messages": [{"role": "user", "content": "tek kelime: merhaba"}], "max_tokens": 3}


async def _direct(llm: httpx.AsyncClient, secret: str) -> int:
    r = await llm.post("/v1/chat/completions", json=BODY, headers={"Authorization": f"Bearer {secret}"}, timeout=120)
    return r.status_code


async def test_key_lifecycle_and_instant_suspension(provisioned_tenant):
    t = provisioned_tenant
    agent = create_agent()
    async with agent.router.lifespan_context(agent):
        owner = portal_client()
        agent_client = httpx.AsyncClient(transport=httpx.ASGITransport(app=agent), base_url="http://agent",
                                         timeout=120)
        direct = httpx.AsyncClient(base_url=str(t["llm"].base_url))
        try:
            r = await owner.get("/auth/login", params={"email": t["email"]})       # kurum realm'i (YT1)
            r = await owner.get("/auth/callback", params=await browser_login(r.headers["location"], t["email"], PASSWORD))
            assert r.status_code == 302

            r = await owner.post("/api-keys", json={"name": "prod", "max_budget": 1},
                                 headers={**CSRF, "Idempotency-Key": "canli-anahtar-1"})
            assert r.status_code == 201, r.text
            created = r.json()
            secret = created["key"]
            replay = (await owner.post("/api-keys", json={"name": "prod", "max_budget": 1},
                                       headers={**CSRF, "Idempotency-Key": "canli-anahtar-1"})).json()
            assert replay["replayed"] and replay["key"] is None and replay["id"] == created["id"]
            assert len((await owner.get("/api-keys")).json()) == 1

            assert await _direct(direct, secret) == 200
            r = await agent_client.post("/v1/chat/completions", json=BODY, headers={"Authorization": f"Bearer {secret}"})
            assert r.status_code == 200, r.text            # Z9: takım ↔ kiracı bağı doğrulandı

            out = await ops_cli("suspend", t["slug"], "--reason", "canli-test")
            assert re.search(r"\((\d+) anahtar", out).group(1) == "1", out
            assert await _direct(direct, secret) == 401      # Z8: beklemeden
            r = await agent_client.post("/v1/chat/completions", json=BODY, headers={"Authorization": f"Bearer {secret}"})
            assert r.status_code in (401, 403)
            r = await owner.post("/api-keys", json={"name": "yeni"}, headers=CSRF)
            assert r.json()["error"]["code"] == "tenant_not_active"

            await ops_cli("reactivate", t["slug"])
            assert await _direct(direct, secret) == 200

            assert (await owner.delete(f"/api-keys/{created['id']}", headers=CSRF)).status_code == 204
            assert await _direct(direct, secret) == 401
            assert (await owner.get("/api-keys")).json() == []
        finally:
            await owner.aclose()
            await agent_client.aclose()
            await direct.aclose()
