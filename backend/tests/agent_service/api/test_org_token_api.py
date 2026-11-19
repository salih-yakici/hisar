"""SG F2: etkileşimli portal anahtarı kurum belirteci ister; kişi, gruplar ve yönetici belirteçten."""
import uuid
from contextlib import asynccontextmanager

import httpx
import pytest
from fastapi import Depends

from apps.agent_service.api.auth import get_caller
from apps.agent_service.dependencies import get_org_token_verifier
from hisar_core.org_token import ORG_TOKEN_HEADER, outgoing_org_token
from hisar_core.permissions import Perm
from tests.core.test_org_token import _token, _verifier

from .test_chat_api import ACME, KEYS, TEAM, FakeLiteLLM, _app

KEYS.update({
    "sk-portal": {"key_alias": "acme/portal-sohbet", "team_id": TEAM, "metadata": {
        "tenant_id": ACME, "purpose": "portal-chat", "user": "portalin-iddiasi", "user_groups": ["yonetim"],
        "manager": True}},
    "sk-is": {"key_alias": "acme/portal-is", "team_id": TEAM, "metadata": {
        "tenant_id": ACME, "purpose": "portal-job", "user": "u-is", "user_groups": ["ik"]}},
})
ASK = {"model": "strong", "messages": [{"role": "user", "content": "Başkent?"}]}


@asynccontextmanager
async def _client(seen=None):
    app = _app(FakeLiteLLM())
    verifier = _verifier()
    app.dependency_overrides[get_org_token_verifier] = lambda: verifier
    if seen is not None:
        @app.get("/_caller")
        async def caller_probe(caller=Depends(get_caller)):
            seen.append((caller, await outgoing_org_token()))
            return {}
    async with (app.router.lifespan_context(app),
                httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://agent") as c):
        yield c


def _tok(**over):
    return _token(**{"tenant_id": ACME, **over})


async def test_portal_chat_key_without_or_with_foreign_token_is_rejected():
    async with _client() as c:
        no = await c.post("/v1/chat/completions", json=ASK, headers={"Authorization": "Bearer sk-portal"})
        other = await c.post("/v1/chat/completions", json=ASK, headers={
            "Authorization": "Bearer sk-portal", ORG_TOKEN_HEADER: _tok(tenant_id=str(uuid.uuid4()))})
        ok = await c.post("/v1/chat/completions", json=ASK, headers={
            "Authorization": "Bearer sk-portal", ORG_TOKEN_HEADER: _tok()})
    assert no.status_code == 401 and other.status_code == 401 and ok.status_code == 200


@pytest.mark.parametrize("key", ["sk-acme", "sk-is"])
async def test_api_and_background_keys_need_no_token(key):
    async with _client() as c:
        r = await c.post("/v1/chat/completions", json=ASK, headers={"Authorization": f"Bearer {key}"})
    assert r.status_code == 200


async def test_identity_groups_and_manager_come_from_token_not_key():
    seen = []
    async with _client(seen) as c:
        member = _tok(permissions=[Perm.CHAT_USE.value], groups=["muhasebe"])
        await c.get("/_caller", headers={"Authorization": "Bearer sk-portal", ORG_TOKEN_HEADER: member})
        manager = _tok(permissions=[Perm.CONTENT_VIEW_ALL.value], groups=["muhasebe"])
        await c.get("/_caller", headers={"Authorization": "Bearer sk-portal", ORG_TOKEN_HEADER: manager})
        await c.get("/_caller", headers={"Authorization": "Bearer sk-is"})
    (m, m_out), (y, _), (job, job_out) = seen
    assert (m.user, m.user_groups, m.manager) == ("u-1", ("muhasebe",), False)     # anahtarın iddiası yok sayılır
    assert m_out == member                                                         # aşağı akış aynı belirteci taşır
    assert y.manager and set(y.user_groups) == {"muhasebe", "yonetim"}             # yönetici: genişletme kabul
    assert (job.user, job.user_groups, job.background, job_out) == ("u-is", ("ik",), True, None)
