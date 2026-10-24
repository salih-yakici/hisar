"""LiteLLMGuardrails: koruyucu + politika + takım bağı yeniden uygulanabilir; takım adı doğrulanır."""
import json
import uuid

import httpx
import pytest

from hisar_core.errors import AppError
from modules.platform.adapters.litellm_guardrails import LiteLLMGuardrails, resource_name

T = uuid.uuid4()
NAME = resource_name(T)
PARAMS = {"guardrail": "litellm_content_filter", "mode": ["pre_call"], "patterns": []}


class FakeLiteLLM:
    def __init__(self, teams=None, guardrails=(), policies=(), attachments=()):
        self.teams = teams if teams is not None else [{"team_id": "tm-1", "team_alias": "acme",
                                                       "metadata": {"tenant_id": str(T)}}]
        self.guardrails, self.policies = list(guardrails), list(policies)
        self.attachments = list(attachments)
        self.writes: list[tuple[str, str, dict | None]] = []
        self.fail = False
        self.not_loaded: set[str] = set()           # geçidin belleğinde olmayan koruyucular (KR)
        self.probes: list[str] = []

    def __call__(self, r: httpx.Request) -> httpx.Response:
        assert r.headers["authorization"] == "Bearer mk"
        if self.fail:
            return httpx.Response(500)
        body = json.loads(r.content) if r.content else None
        path = r.url.path
        if path == "/guardrails/apply_guardrail":
            self.probes.append(body["guardrail_name"])
            assert body["text"] == "."                                                   # içerik gönderilmez
            return httpx.Response(404 if body["guardrail_name"] in self.not_loaded else 200, json={})
        if r.method == "GET":
            return httpx.Response(200, json={
                "/team/list": self.teams, "/v2/guardrails/list": {"guardrails": self.guardrails},
                "/policies/list": {"policies": self.policies},
                "/policies/attachments/list": {"attachments": self.attachments}}[path])
        self.writes.append((r.method, path, body))
        return httpx.Response(200, json={})


def _gw(fake):
    return LiteLLMGuardrails(httpx.AsyncClient(transport=httpx.MockTransport(fake)), base_url="http://l", master_key="mk")


async def test_first_apply_creates_guardrail_policy_and_team_attachment():
    fake = FakeLiteLLM()
    await _gw(fake).apply(T, "acme", {"": PARAMS})
    assert fake.writes == [
        ("POST", "/guardrails", {"guardrail": {"guardrail_name": NAME, "litellm_params": PARAMS, "guardrail_info": {}}}),
        ("POST", "/policies", {"policy_name": NAME, "guardrails_add": [NAME],
                               "description": "Hisar kurum koruma kuralları (ADR-019)"}),
        ("POST", "/policies/attachments", {"policy_name": NAME, "teams": ["acme"]}),
    ]


async def test_reapply_updates_in_place_without_duplicates():
    fake = FakeLiteLLM(guardrails=[{"guardrail_id": "g-1", "guardrail_name": NAME},
                                   {"guardrail_id": "g-2", "guardrail_name": "baskasi"}],
                       policies=[{"policy_name": NAME}],
                       attachments=[{"attachment_id": "a-1", "policy_name": NAME, "teams": ["acme"]}])
    await _gw(fake).apply(T, "acme", {"": PARAMS})
    assert [(m, p) for m, p, _ in fake.writes] == [("PUT", "/guardrails/g-1")]


async def test_none_params_detach_only_this_tenants_policy():
    fake = FakeLiteLLM(attachments=[{"attachment_id": "a-1", "policy_name": NAME, "teams": ["acme"]},
                                    {"attachment_id": "a-2", "policy_name": "hisar-baska", "teams": ["rakip"]}])
    await _gw(fake).apply(T, "acme", {"": None})
    assert fake.writes == [("DELETE", "/policies/attachments/a-1", None)]


async def test_none_params_also_delete_policy_and_guardrail_to_free_callback():
    """KR: bağı kalkan koruyucu geçitte kalırsa geri çağrı yer tutar; sınır dolunca yenisi yüklenmez."""
    fake = FakeLiteLLM(guardrails=[{"guardrail_id": "g-1", "guardrail_name": NAME},
                                   {"guardrail_id": "g-2", "guardrail_name": "hisar-baska"}],
                       policies=[{"policy_name": NAME}, {"policy_name": "hisar-baska"}],
                       attachments=[{"attachment_id": "a-1", "policy_name": NAME, "teams": ["acme"]}])
    await _gw(fake).apply(T, "acme", {"": None})
    assert fake.writes == [("DELETE", "/policies/attachments/a-1", None),
                           ("DELETE", f"/policies/name/{NAME}/all-versions", None),
                           ("DELETE", "/guardrails/g-1", None)]


async def test_apply_fails_closed_when_gateway_did_not_load_guardrail():
    fake = FakeLiteLLM()
    fake.not_loaded = {NAME + "-sagla"}
    with pytest.raises(AppError) as e:
        await _gw(fake).apply(T, "acme", {"": PARAMS, "-sagla": PARAMS})
    assert (e.value.code, e.value.status) == ("guardrail_not_loaded", 502)
    assert fake.probes == [NAME, NAME + "-sagla"]


async def test_tenants_missing_and_remove():
    other = uuid.uuid4()
    fake = FakeLiteLLM(guardrails=[{"guardrail_id": "g-1", "guardrail_name": NAME},
                                   {"guardrail_id": "g-2", "guardrail_name": NAME + "-sagla"},
                                   {"guardrail_id": "g-3", "guardrail_name": resource_name(other)},
                                   {"guardrail_id": "g-4", "guardrail_name": "baskasinin-koruyucusu"}])
    gw = _gw(fake)
    assert await gw.tenants() == {T, other}
    fake.not_loaded = {NAME}
    assert await gw.missing(T, ["", "-sagla"]) == [""]
    await gw.remove(T)
    assert fake.writes == [("DELETE", "/guardrails/g-1", None), ("DELETE", "/guardrails/g-2", None)]


@pytest.mark.parametrize("teams", [
    [],                                                                                   # takım yok
    [{"team_alias": "acme", "metadata": {"tenant_id": str(uuid.uuid4())}}],               # başka kiracının
    [{"team_alias": "acme", "metadata": {"tenant_id": str(T)}},
     {"team_alias": "acme", "metadata": {"tenant_id": str(uuid.uuid4())}}],               # ad iki kez: bağ ikisine de gider
])
async def test_team_alias_must_be_unique_and_ours(teams):
    fake = FakeLiteLLM(teams=teams)
    with pytest.raises(AppError) as e:
        await _gw(fake).apply(T, "acme", {"": PARAMS})
    assert e.value.code == "guardrail_conflict" and fake.writes == []


async def test_gateway_error_is_unavailable():
    fake = FakeLiteLLM()
    fake.fail = True
    with pytest.raises(AppError) as e:
        await _gw(fake).apply(T, "acme", {"": PARAMS})
    assert (e.value.code, e.value.status) == ("guardrail_unavailable", 502)


async def test_each_guardrail_gets_own_policy_and_attachment():
    fake = FakeLiteLLM(policies=[{"policy_name": NAME}],
                       attachments=[{"attachment_id": "a-1", "policy_name": NAME, "teams": ["acme"]}])
    code = {"guardrail": "custom_code", "custom_code": "def apply_guardrail(i, r, t): return allow()"}
    await _gw(fake).apply(T, "acme", {"": None, "-sagla": code})
    assert fake.writes == [
        ("DELETE", "/policies/attachments/a-1", None),                                   # içerik filtresi kapandı
        ("DELETE", f"/policies/name/{NAME}/all-versions", None),
        ("POST", "/guardrails", {"guardrail": {"guardrail_name": NAME + "-sagla", "litellm_params": code,
                                               "guardrail_info": {}}}),
        ("POST", "/policies", {"policy_name": NAME + "-sagla", "guardrails_add": [NAME + "-sagla"],
                               "description": "Hisar kurum koruma kuralları (ADR-019)"}),
        ("POST", "/policies/attachments", {"policy_name": NAME + "-sagla", "teams": ["acme"]}),
    ]
