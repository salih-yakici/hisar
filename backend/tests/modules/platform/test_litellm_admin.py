"""LiteLLMAdmin: sayfalama ve askıya alma — sahte LiteLLM'e karşı (security Y2, Z8)."""
import json
import uuid

import httpx
import pytest

from modules.platform.adapters.litellm_admin import LiteLLMAdmin


class FakeLiteLLM:
    def __init__(self, n_keys: int, page_size_cap: int = 100) -> None:
        self.keys = [{"token": f"h{i:04d}", "team_id": "team-a", "key_alias": f"acme/k{i}", "key_name": "sk-...x",
                      "spend": 0, "blocked": False} for i in range(n_keys)]
        self.cap = page_size_cap
        self.blocked: set[str] = set()
        self.team_blocked = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/key/list":
            size = min(int(request.url.params["size"]), self.cap)
            page = int(request.url.params.get("page", 1))
            chunk = self.keys[(page - 1) * size: page * size]
            pages = max(1, -(-len(self.keys) // size))
            return httpx.Response(200, json={"keys": chunk, "total_pages": pages, "current_page": page,
                                             "total_count": len(self.keys)})
        if path == "/key/block":
            self.blocked.add(json.loads(request.content)["key"])
            return httpx.Response(200, json={})
        if path == "/team/block":
            self.team_blocked = True
            return httpx.Response(200, json={})
        return httpx.Response(404)


@pytest.mark.parametrize("n", [0, 1, 100, 101, 250])
async def test_list_keys_reads_all_pages(n):
    fake = FakeLiteLLM(n)
    async with httpx.AsyncClient(transport=httpx.MockTransport(fake)) as http:
        keys = await LiteLLMAdmin(http, base_url="http://llm", master_key="m").list_keys("team-a")
    assert len(keys) == n and len({k.id for k in keys}) == n


async def test_suspend_blocks_every_key_beyond_first_page():
    """Z8 + Y2: 100'den fazla anahtarda da her anahtar anında engellenir."""
    fake = FakeLiteLLM(230)
    async with httpx.AsyncClient(transport=httpx.MockTransport(fake)) as http:
        n = await LiteLLMAdmin(http, base_url="http://llm", master_key="m").suspend_team("team-a")
    assert n == 230 and len(fake.blocked) == 230 and fake.team_blocked


@pytest.mark.parametrize("user", ["kc-sub-1", None])
async def test_chat_key_carries_user_id_for_per_user_mcp_tokens(user):
    """ADR-072 / KK1: sohbet anahtarı kullanıcının kalıcı kimliğini `user_id` olarak taşır (kiracı takımında kalır);
    kimliksiz anahtar `user_id` almaz."""
    sent: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"key": "sk-x", "token": "h1"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        await LiteLLMAdmin(http, base_url="http://llm", master_key="m").create_chat_key(
            "team-a", uuid.uuid4(), "acme", ("ik",), 600, user=user)
    body = sent[0]
    assert body["team_id"] == "team-a"
    assert body.get("user_id") == user and body["metadata"].get("user") == user


async def test_task_key_is_task_purpose_with_task_id():
    """OT O1: görev anahtarı amaç `task`, görev kimliği ve sahibinin kimliğiyle (harness yazmayı vermez)."""
    sent: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"key": "sk-x", "token": "h1"})

    task = uuid.uuid4()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        await LiteLLMAdmin(http, base_url="http://llm", master_key="m").create_chat_key(
            "team-a", uuid.uuid4(), "acme", ("ik",), 600, user="kc-1", manager=True, task_id=task)
    meta = sent[0]["metadata"]
    assert meta["purpose"] == "task" and meta["task_id"] == str(task) and meta["manager"] is True
    assert sent[0]["user_id"] == "kc-1" and "/task-" in sent[0]["key_alias"]
    assert "tpm_limit" not in sent[0] and "max_budget" not in sent[0]       # sınır verilmediyse alan yok


async def test_task_key_budget_uses_litellm_key_limits():
    """OT O4: görev bütçesi LiteLLM'in kendi anahtar alanlarıyla (aşımda istek LiteLLM'de reddedilir)."""
    sent: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"key": "sk-x", "token": "h1"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        await LiteLLMAdmin(http, base_url="http://llm", master_key="m").create_chat_key(
            "team-a", uuid.uuid4(), "acme", (), 600, user="kc-1", task_id=uuid.uuid4(), task_level=4,
            tpm_limit=20000, max_budget=1.5)
    assert sent[0]["tpm_limit"] == 20000 and sent[0]["max_budget"] == 1.5
    assert sent[0]["metadata"]["task_level"] == 4


async def test_judge_key_body_passes_the_admin_gate():
    """KS K1 / 9a: kurumun yargıç anahtarı kurum takımında, amaç `guard-judge`, tek model, genel koruyuculardan çıkış;
    gövde litellm-admin'in guard-service kuralından geçer, portal kuralından geçmez. Anahtar listesinde görünmez."""
    from modules.platform.contract import CALL_KEY_TTL_S, GUARD_JUDGE_OPT_OUT, INTERNAL_PURPOSES
    from modules.platform.domain.litellm_gate import DeniedError, GateRules, check, check_guard
    sent: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"key": "sk-x", "token": "h1"})

    tenant = uuid.uuid4()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        await LiteLLMAdmin(http, base_url="http://gate", master_key="g").create_chat_key(
            "team-a", tenant, "guard-judge", (), CALL_KEY_TTL_S, purpose="guard-judge", models=("hisar-qwen",))
    body = sent[0]
    assert body["team_id"] == "team-a" and body["models"] == ["hisar-qwen"] and body["duration"] == f"{CALL_KEY_TTL_S}s"
    assert body["metadata"] == {"tenant_id": str(tenant), "purpose": "guard-judge", "user_groups": [],
                                "opted_out_global_guardrails": list(GUARD_JUDGE_OPT_OUT)}
    assert body["key_alias"].startswith("guard-judge/koruma-") and "user_id" not in body
    rules = GateRules(customer_models=frozenset({"hisar-qwen"}), models=frozenset({"hisar-qwen"}))
    check_guard("POST", "/key/generate", body, rules)
    with pytest.raises(DeniedError):
        check("POST", "/key/generate", body, rules)
    assert "guard-judge" in INTERNAL_PURPOSES



async def test_phone_key_is_bound_to_one_assistant_without_person_or_groups():
    """TEL K1 (security P1, S4): telefon anahtarı amaç `voice-phone`, bağlı asistan yalnızca üst veride
    (`phone.assistant`), kimlik `phone:<numara kimliği>`; grup, yönetici, `user_id` ve model listesi yok. Gövde
    portalın geçit kuralından geçer (yargıç dışı amaç); anahtar müşteri listesinde görünmez."""
    from modules.platform.contract import CALL_KEY_TTL_S, INTERNAL_PURPOSES, PHONE_PURPOSE
    from modules.platform.domain.litellm_gate import GateRules, check
    sent: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(json.loads(request.content))
        return httpx.Response(200, json={"key": "sk-x", "token": "h1"})

    tenant, number = uuid.uuid4(), uuid.uuid4()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        assert await LiteLLMAdmin(http, base_url="http://gate", master_key="g").create_phone_key(
            "team-a", tenant, "acme", "destek", number, ttl_s=CALL_KEY_TTL_S) == ("h1", "sk-x")
    body = sent[0]
    assert body["metadata"] == {"tenant_id": str(tenant), "purpose": "voice-phone", "user_groups": [],
                                "user": f"phone:{number}", "phone": {"assistant": "destek"}}
    assert set(body) == {"team_id", "duration", "key_alias", "metadata"}
    assert body["team_id"] == "team-a" and body["duration"] == f"{CALL_KEY_TTL_S}s"
    assert body["key_alias"].startswith("acme/telefon-destek-")
    check("POST", "/key/generate", body, GateRules())
    assert PHONE_PURPOSE == "voice-phone" and PHONE_PURPOSE in INTERNAL_PURPOSES

async def test_team_gets_only_customer_models_and_sync_updates_teams_and_ingest_key():
    """Takım izni yalnızca kurum modelleri. Gerçek katalogda açık `customer = false` model olmayabilir (Q4: koruma
    beklemede), bu yüzden katalog kopyasına deneme platform modeli eklenir; kurum süzgeci kalkarsa test düşer."""
    import tomllib

    from hisar_core.config import INFRA_DIR
    from modules.inference.domain.catalog import parse
    from modules.platform.adapters.litellm_admin import SYSTEM_INGEST_ALIAS
    raw = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))
    models = raw["vllm"]["models"]
    models["deneme-platform"] = {"kind": "chat", "customer": False, "context": 8192, "gpu_share": 0.0,
                                 "args": ["--language-model-only"],
                                 "port": max(m.get("port", 0) for m in models.values()) + 1}
    cat = parse(raw, "vllm")
    platform = cat.models["deneme-platform"].name
    writes: list[tuple[str, dict]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/team/list":
            return httpx.Response(200, json=[{"team_id": "t1", "metadata": {"tenant_id": "x"}},
                                             {"team_id": "t-sistem", "metadata": {}}])
        if path == "/key/list":
            assert request.url.params["key_alias"] == SYSTEM_INGEST_ALIAS
            return httpx.Response(200, json={"keys": [{"token": "h-ingest", "key_alias": SYSTEM_INGEST_ALIAS}]})
        writes.append((path, json.loads(request.content)))
        return httpx.Response(200, json={"team_id": "t2"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        admin = LiteLLMAdmin(http, base_url="http://llm", master_key="m", models=cat)
        assert await admin.sync_models() == (1, True)                       # yalnızca kurum takımları
        assert writes == [("/team/update", {"team_id": "t1", "models": cat.customer_names()}),
                          ("/key/update", {"key": "h-ingest", "models": [cat.name("embedding")]})]
        assert platform not in writes[0][1]["models"] and cat.name("strong") in writes[0][1]["models"]
        writes.clear()
        await admin.ensure_team(uuid.uuid4(), "acme")
    assert writes[0][0] == "/team/new" and writes[0][1]["models"] == cat.customer_names()
    assert platform not in writes[0][1]["models"] and cat.name("strong") in writes[0][1]["models"]
