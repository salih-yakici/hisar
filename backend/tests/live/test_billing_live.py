"""Kurum fiyatı ve aylık bütçe uçtan uca (ADR-030), gerçek LiteLLM + agent-service:

operatör kurum çarpanını ve küçük bir aylık bütçe yazar → LiteLLM takım bütçesi liste biriminde (bütçe / çarpan,
takvim ayı) → kurumun anahtarıyla çağrılar harcama üretir (liste fiyatı > 0) → bütçe dolunca agent-service
budget_exceeded döner, LiteLLM'in ham mesajı (takım kimliği) müşteriye gitmez → portal kullanım raporu kurum
fiyatıyla ve bu ayki harcamayla."""
import asyncio

import httpx
import pytest

from apps.agent_service.main import create_app as create_agent
from apps.portal_api.config import get_ops_settings
from hisar_core.config import CoreSettings
from hisar_core.db import make_engine
from modules.inference.adapters.toml_catalog import catalog, load
from modules.platform.adapters.litellm_admin import LiteLLMAdmin
from modules.platform.adapters.pg_ops import PgOpsDirectory
from modules.platform.domain.billing import Billing

pytestmark = pytest.mark.live
MEDIUM = load(CoreSettings().models_file, CoreSettings().model_backend).name("medium")


async def test_monthly_budget_stops_calls_with_clear_error(provisioned_tenant):
    t, s = provisioned_tenant, get_ops_settings()
    ops_engine = make_engine(s.ops_database_url)
    http = httpx.AsyncClient(timeout=30)
    litellm = LiteLLMAdmin(http, base_url=s.litellm_base_url, master_key=s.litellm_master_key,
                           models=catalog(s.models_file, s.model_backend))
    agent = create_agent()
    try:
        team = next(x["team_id"] for x in (await t["llm"].get("/team/list")).json()
                    if (x.get("metadata") or {}).get("tenant_id") == str(t["tenant_id"]))
        billing = Billing(price_factor=0.5, monthly_budget=0.0002)
        await PgOpsDirectory(ops_engine).set_billing(t["tenant_id"], billing, "ops:canli-test")
        await litellm.set_team_budget(team, billing.to_list(billing.monthly_budget))
        info = (await t["llm"].get("/team/info", params={"team_id": team})).json()["team_info"]
        assert info["max_budget"] == pytest.approx(0.0004) and info["budget_duration"] == "1mo"

        _, secret = await litellm.create_key(team, t["tenant_id"], t["slug"], "butce", None, None)
        body = {"model": MEDIUM, "messages": [{"role": "user", "content": "üç cümleyle kendini tanıt"}],
                "max_tokens": 60}
        codes = []
        async with agent.router.lifespan_context(agent), \
                httpx.AsyncClient(transport=httpx.ASGITransport(app=agent), base_url="http://agent", timeout=120) as c:
            for _ in range(8):
                r = await c.post("/v1/chat/completions", json=body, headers={"Authorization": f"Bearer {secret}"})
                codes.append(r.status_code)
                if r.status_code == 429:
                    assert r.json()["error"]["code"] == "budget_exceeded" and team not in r.text
                    break
        assert codes[0] == 200 and codes[-1] == 429, codes
        # LiteLLM bütçeyi önbellekten anında keser; takım harcamasını veritabanına toplu yazar (gecikme ölçülür)
        spent, started = 0.0, asyncio.get_running_loop().time()
        for _ in range(24):
            spent = await litellm.team_spend(team)
            if spent > 0:
                break
            await asyncio.sleep(5)
        waited = asyncio.get_running_loop().time() - started
        print(f"takım harcaması {spent:.6f} (liste), kalıcılaşma ~{waited:.0f} sn")
        assert spent > 0.0004                                                   # liste fiyatıyla gerçek harcama
    finally:
        await http.aclose()
        await ops_engine.dispose()
