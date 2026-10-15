"""HTTP sözleşmesi: Playground düz model (docs/03 › Playground)."""
from apps.portal_api.dependencies import get_model_catalog
from hisar_core.identity import Role

from ..fakes import claims
from .conftest import CSRF, sign_in
from .test_chat_api import _setup

URL = "/playground/chat"
MSG = [{"role": "user", "content": "Merhaba"}]


async def test_plain_model_uses_tenant_chat_key_without_groups(client, idp, world, gateway, assistants):
    await _setup(client, idp, world, groups=("yonetim",))
    r = await client.post(URL, json={"model": "medium", "system_prompt": "  Kısa yaz.  ", "temperature": 0.6,
                                     "messages": MSG}, headers=CSRF)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["answer"] == "Merhaba!" and body["sources"] == [] and body["steps"] == []
    assert body["usage"] == {"prompt_tokens": 12, "completion_tokens": 3} and body["duration_ms"] >= 0
    call = assistants.calls[0]
    medium = get_model_catalog().name("medium")                         # rol → katalogdaki ad (ADR-026)
    assert medium.startswith(f"{get_model_catalog().prefix}-")
    assert (call["assistant"], call["system"], call["temperature"]) == (medium, "Kısa yaz.", 0.6)
    assert call["groups"] == () and call["metadata"] == {}                 # anahtar hiçbir koleksiyonu görmez
    assert gateway.keys[gateway.chat_secrets[call["key"]][0]].team_id == "team-acme"   # harcama kiracıya


async def test_blank_system_prompt_is_omitted_and_member_allowed(client, idp, world, assistants):
    t = await _setup(client, idp, world)
    world.add_user(t, "u-uye", role=Role.MEMBER)
    await sign_in(client, idp, claims("u-uye", "acme"))
    r = await client.post(URL, json={"model": "strong", "system_prompt": "   ", "messages": MSG}, headers=CSRF)
    assert r.status_code == 200, r.text
    assert assistants.calls[0]["system"] is None and assistants.calls[0]["temperature"] == 0.2


async def test_validation_and_rate_limit(client, idp, world, assistants, limiter):
    t = await _setup(client, idp, world)
    for body in ({"model": "embedding", "messages": MSG}, {"model": "gpt-4o", "messages": MSG},
                 {"model": "strong", "temperature": 1.5, "messages": MSG},
                 {"model": "strong", "system_prompt": "x" * 8001, "messages": MSG},
                 {"model": "strong", "messages": []}):
        r = await client.post(URL, json=body, headers=CSRF)
        assert r.json()["error"]["code"] == "validation_error", body
    limiter.counts[f"agent:{t.id}"] = 30
    r = await client.post(URL, json={"model": "strong", "messages": MSG}, headers=CSRF)
    assert (r.status_code, r.json()["error"]["code"]) == (429, "rate_limited")
    assert assistants.calls == []


async def test_requires_session_and_csrf(client, idp, world):
    r = await client.post(URL, json={"model": "strong", "messages": MSG})
    assert r.status_code in (401, 403)
    await _setup(client, idp, world)
    r = await client.post(URL, json={"model": "strong", "messages": MSG})
    assert r.status_code == 403


async def test_models_lists_catalog_names_per_role(client, idp, world):
    await _setup(client, idp, world)
    r = await client.get("/playground/models")
    assert r.status_code == 200, r.text
    cat = get_model_catalog()
    assert r.json() == [{"role": "strong", "name": cat.name("strong"), "kind": "chat"},
                        {"role": "medium", "name": cat.name("medium"), "kind": "chat"},
                        {"role": "embedding", "name": cat.name("embedding"), "kind": "embedding"}]
    assert all(m["name"].startswith(f"{cat.prefix}-") for m in r.json())


async def test_available_models_are_catalog_roles_with_real_names(client, idp, world):
    """H18: asistanda ve playground'da seçilebilenler katalogdan; ekranda modelin gerçek adı (hisar-…)."""
    await _setup(client, idp, world)
    r = await client.get("/models")
    assert r.status_code == 200, r.text
    cat = get_model_catalog()
    assert r.json() == [{"role": role, "name": cat.name(role), "context": cat.model(role).context}
                        for role in ("strong", "medium")]
    assert all(m["name"].startswith("hisar-") for m in r.json())
