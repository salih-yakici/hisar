"""platform `ApiKeys` (ANAYASA §9 sözleşme testi; DZ3 A1). Aynı testler sahteye (`FakeApiKeys`) ve gerçek
uygulamaya (`LiteLLMApiKeys`, canlı LiteLLM; `make test-live`) karşı. Gerçek taraf dış bileşene (LiteLLM
`/key/info`) gittiği için canlı işaretli; kurum bağı iki tarafta da `FakeTenantGuard` (`TenantGuard`'ın kendi
sözleşme testi `test_platform_contract.py`).

Kullanıcı tarafı — agent-service, rag-service, voice-service ve harness `CallerService` şuna dayanır:
- bilinmeyen anahtar `invalid_api_key` (401);
- kurum bağı LiteLLM takımıyla: meta verideki kurumun takımı anahtarın takımı değilse ya da kurum yoksa
  `key_not_bound_to_tenant` (403) — meta veri tek başına yetki vermez (Z9);
- etkin olmayan kurum `tenant_not_active` (403);
- geçerli anahtarda kurum, takım, takma ad ve meta veri (gruplar, amaç) döner; bütçe dolmuşsa işaretli.
"""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

import httpx
import pytest

from hisar_core.errors import AppError
from modules.platform.adapters.litellm_keys import LiteLLMApiKeys
from modules.platform.contract import ApiKeys
from tests.contracts.platform.fakes import FakeApiKeys, FakeTenantGuard


class _Keys:
    """Sağlayıcı: anahtar üretir (sahte kayıt ya da LiteLLM master key ile) ve doğrulayıcıyı verir."""

    def __init__(self, guard: FakeTenantGuard, fake: FakeApiKeys | None, llm: httpx.AsyncClient | None) -> None:
        self.guard, self._fake, self._llm = guard, fake, llm
        self._teams: list[str] = []

    def reader(self) -> ApiKeys:
        return self._fake or LiteLLMApiKeys(self._llm, self.guard)

    async def team(self) -> str:
        if self._fake is not None:
            return f"takim-{uuid4().hex[:8]}"
        r = await self._llm.post("/team/new", json={"team_alias": f"sozlesme-{uuid4().hex[:8]}"})
        r.raise_for_status()
        self._teams.append(r.json()["team_id"])
        return self._teams[-1]

    async def key(self, team: str, tenant: UUID | str, alias: str, max_budget: float | None = None) -> str:
        metadata = {"tenant_id": str(tenant), "purpose": "api"}
        if self._fake is not None:
            secret = f"sk-{uuid4().hex}"
            self._fake.add(secret, team, metadata, alias=alias, max_budget=max_budget)
            return secret
        body = {"team_id": team, "key_alias": alias, "metadata": metadata,
                **({"max_budget": max_budget} if max_budget is not None else {})}
        r = await self._llm.post("/key/generate", json=body)
        r.raise_for_status()
        return r.json()["key"]

    async def cleanup(self) -> None:
        if self._llm is not None and self._teams:
            for team in self._teams:
                keys = (await self._llm.get("/key/list", params={"team_id": team})).json().get("keys", [])
                if keys:
                    await self._llm.post("/key/delete", json={"keys": keys})
            await self._llm.post("/team/delete", json={"team_ids": self._teams})


@asynccontextmanager
async def _live() -> AsyncIterator[httpx.AsyncClient]:
    from apps.portal_api.config import get_ops_settings

    s = get_ops_settings()
    async with httpx.AsyncClient(base_url=s.litellm_base_url, timeout=30,
                                 headers={"Authorization": f"Bearer {s.litellm_master_key}"}) as llm:
        yield llm


@pytest.fixture(params=["sahte", pytest.param("litellm", marks=pytest.mark.live)])
async def keys(request):
    guard = FakeTenantGuard()
    if request.param == "sahte":
        yield _Keys(guard, FakeApiKeys(guard), None)
        return
    async with _live() as llm:
        side = _Keys(guard, None, llm)
        try:
            yield side
        finally:
            await side.cleanup()


async def _code(keys: ApiKeys, key: str) -> str:
    with pytest.raises(AppError) as e:
        await keys.authenticate(key)
    return e.value.code


async def test_binding_status_and_identity(keys):
    reader = keys.reader()
    tenant, other = uuid4(), uuid4()
    team, other_team = await keys.team(), await keys.team()
    keys.guard.bindings = {tenant: ("active", team), other: ("active", other_team)}
    good = await keys.key(team, tenant, "uretim")
    identity = await reader.authenticate(good)
    assert (identity.tenant_id, identity.team_id, identity.alias) == (tenant, team, "uretim")
    assert identity.metadata["purpose"] == "api" and not identity.budget_exhausted
    assert await _code(reader, f"sk-{uuid4().hex}") == "invalid_api_key"
    claims_other = await keys.key(team, other, "iddia")                  # meta veri başka kurumu iddia ediyor
    assert await _code(reader, claims_other) == "key_not_bound_to_tenant"
    unknown = await keys.key(team, uuid4(), "bilinmeyen")
    assert await _code(reader, unknown) == "key_not_bound_to_tenant"
    keys.guard.bindings[tenant] = ("suspended", team)
    assert await _code(reader, good) == "tenant_not_active"
