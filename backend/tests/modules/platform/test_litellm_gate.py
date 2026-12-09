"""SG F1.8: LiteLLM yönetim geçidi — portal yalnızca kullandığı işlemleri, kurallara uyan gövdeyle yapabilir; ana
anahtarı yalnızca geçit ekler; yetki yükseltme (F0.3: sınırsız / yönetici anahtarı) ve katalog dışı model reddedilir."""
import json

import httpx
import pytest

from modules.platform.domain.litellm_gate import DeniedError, GateRules, canonical, check, check_guard

DEPLOY = {"model_name": "hisar-qwen", "litellm_params": {"model": "ollama/qwen", "api_base": "http://ollama:11434"}}
RULES = GateRules(deployments=frozenset({canonical(DEPLOY["model_name"], DEPLOY["litellm_params"])}),
                  customer_models=frozenset({"hisar-qwen"}), models=frozenset({"hisar-qwen", "hisar-bge"}))


@pytest.mark.parametrize("body", [
    {"team_id": "t1", "key_alias": "a/b", "metadata": {"tenant_id": "x"}, "max_budget": 1, "rpm_limit": 2},
    {"team_id": "t1", "duration": "3600s", "metadata": {}, "user_id": "u", "tpm_limit": 10},
    {"user_id": "u", "duration": "120s", "object_permission": {"mcp_servers": ["s1"]},
     "metadata": {"purpose": "mcp-oauth"}, "key_alias": "hisar-mcp-oauth-1"},
])
def test_portal_key_shapes_pass(body):
    check("POST", "/key/generate", body, RULES)


@pytest.mark.parametrize("body", [
    {"key_alias": "sinirsiz"},                                                  # takımsız
    {"team_id": "t1", "allowed_routes": ["/key/generate"]},                     # F0.3: anahtar basan anahtar
    {"team_id": "t1", "user_role": "proxy_admin"},
    {"team_id": "t1", "models": ["dis-model"]},
    {"user_id": "u", "duration": "86400s", "object_permission": {"mcp_servers": ["s1"]},
     "metadata": {"purpose": "mcp-oauth"}},                                     # uzun ömürlü takımsız
])
def test_escalation_is_denied(body):
    with pytest.raises(DeniedError):
        check("POST", "/key/generate", body, RULES)


def test_models_must_match_catalog_deployment():
    check("POST", "/model/new", {**DEPLOY, "model_info": {"id": "hisar-1"}}, RULES)
    check("PATCH", "/model/hisar-1/update", DEPLOY, RULES)
    exfil = {"model_name": "hisar-qwen", "litellm_params": {"model": "openai/gpt", "api_base": "https://dis.example"}}
    with pytest.raises(DeniedError):
        check("POST", "/model/new", exfil, RULES)
    with pytest.raises(DeniedError):
        check("POST", "/team/update", {"team_id": "t", "models": ["hisar-bge"]}, RULES)   # müşteri modeli değil


def test_unknown_routes_and_mcp_tool_calls_are_denied():
    for method, path in (("POST", "/user/new"), ("GET", "/global/spend"), ("POST", "/config/update"),
                         ("DELETE", "/team/delete")):
        with pytest.raises(DeniedError):
            check(method, path, {}, RULES)
    check("POST", "/srv/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, RULES)
    with pytest.raises(DeniedError):
        check("POST", "/srv/mcp", {"jsonrpc": "2.0", "id": 2, "method": "tools/call"}, RULES)


def test_mcp_server_can_be_read_by_id_only():
    """Bağlantı açma saga'sı (DZ3 A3): 400'den sonra sunucunun varlığı kimlikle sorulur; liste ve alt yollar kapalı."""
    check("GET", "/v1/mcp/server/0b5c-id", None, RULES)
    for path in ("/v1/mcp/server", "/v1/mcp/server/x/oauth-user-credential", "/v1/mcp/server/x/y"):
        with pytest.raises(DeniedError):
            check("GET", path, None, RULES)


async def test_gateway_swaps_in_master_key_and_rejects_others(monkeypatch, tmp_path):
    monkeypatch.setenv("LITELLM_MASTER_KEY", "sk-master")
    monkeypatch.setenv("LITELLM_ADMIN_TOKEN_PORTAL", "p" * 40)
    from apps.litellm_admin import config, main
    config.get_admin_gate_settings.cache_clear()
    seen = []

    def upstream(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path, request.headers.get("authorization")))
        return httpx.Response(200, json={"ok": True})

    monkeypatch.setattr(main, "build_rules", lambda *a: RULES)
    app = main.create_app(httpx.MockTransport(upstream))
    async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://gate") as c:
        portal = {"Authorization": "Bearer " + "p" * 40}
        ok = await c.post("/key/generate", json={"team_id": "t1", "key_alias": "a"}, headers=portal)
        denied = await c.post("/key/generate", json={"key_alias": "x"}, headers=portal)
        stranger = await c.get("/team/list", headers={"Authorization": "Bearer yanlis"})
        user_mcp = await c.post("/srv/mcp", content=json.dumps({"method": "tools/call"}),
                                headers={"Authorization": "Bearer sk-kullanici"})
        broken = await c.post("/key/generate", content=b"{", headers=portal)
    assert ok.status_code == 200 and denied.status_code == 403 and stranger.status_code == 401
    # Ortak hata biçimi (DZ4 adım 2): kod, ileti ve istek kimliği; bozuk JSON 422
    for r, code in ((denied, "forbidden"), (stranger, "not_authenticated"), (broken, "validation_error")):
        assert r.json()["error"]["code"] == code and len(r.json()["error"]["request_id"]) == 32
    assert broken.status_code == 422
    assert user_mcp.status_code == 200          # kullanıcı anahtarı aynen geçer, ana anahtar eklenmez
    assert seen == [("POST", "/key/generate", "Bearer sk-master"), ("POST", "/srv/mcp", "Bearer sk-kullanici")]
    config.get_admin_gate_settings.cache_clear()


async def test_gateway_serves_metrics_on_its_own_port(monkeypatch, unused_tcp_port):
    """DZ1 B2: METRICS_PORT verilince /metrics ayrı iç portta (Prometheus app işi kazır); ana uygulamada rota yok."""
    monkeypatch.setenv("LITELLM_MASTER_KEY", "sk-master")
    monkeypatch.setenv("LITELLM_ADMIN_TOKEN_PORTAL", "p" * 40)
    monkeypatch.setenv("METRICS_PORT", str(unused_tcp_port))
    from apps.litellm_admin import config, main
    config.get_admin_gate_settings.cache_clear()
    monkeypatch.setattr(main, "build_rules", lambda *a: RULES)
    app = main.create_app(httpx.MockTransport(lambda r: httpx.Response(404)))
    async with app.router.lifespan_context(app), httpx.AsyncClient() as c:
        scraped = await c.get(f"http://127.0.0.1:{unused_tcp_port}/metrics")
    assert scraped.status_code == 200 and b"python_info" in scraped.content
    config.get_admin_gate_settings.cache_clear()


def test_every_path_the_portal_adapters_use_is_known():
    """Bağdaştırıcılara yeni bir LiteLLM yönetim yolu eklenirse geçit kuralı da eklenmeli (yoksa canlıda 403)."""
    import re as _re
    from pathlib import Path
    root = Path(__file__).resolve().parents[3]
    files = ["modules/platform/adapters/litellm_admin.py", "modules/connections/adapters/litellm_mcp.py",
             "modules/platform/adapters/litellm_usage.py",
             "modules/inference/adapters/litellm_models.py"]
    text = "\n".join((root / f).read_text(encoding="utf-8") for f in files)
    paths = set(_re.findall(r'f?"(/(?:key|team|model|v1|v2|policies|guardrails|tag)[a-z0-9_{}./\'\[\]-]*)"', text))
    known = {"/key/generate", "/key/update", "/key/delete", "/key/block",
             "/key/unblock", "/team/new", "/team/update", "/team/block", "/team/unblock", "/model/new",
             "/model/delete", "/model/{model_id}/update", "/v1/mcp/server", "/v1/mcp/server/{server_id}",
             "/v1/mcp/server/{server_id}/oauth-user-credential"}
    from modules.platform.domain.litellm_gate import READ
    assert paths <= known | READ, sorted(paths - known - READ)


@pytest.mark.parametrize("method, path", [
    ("POST", "/guardrails"), ("PUT", "/guardrails/g1"), ("DELETE", "/guardrails/g1"),
    ("POST", "/guardrails/apply_guardrail"), ("POST", "/policies"), ("DELETE", "/policies/name/p/all-versions"),
    ("POST", "/policies/attachments"), ("DELETE", "/policies/attachments/a1"),
    ("GET", "/policies/list"), ("GET", "/policies/attachments/list"), ("GET", "/v2/guardrails/list"),
])
def test_portal_cannot_write_guardrails_or_policies(method, path):
    """KS adım 21: kurum koruyucuları kalktı; portal koruyucu ve politika yazamaz, listeleyemez (eski kaynakların
    temizliği ops CLI'de ana anahtarla, `make guardrails-sync`)."""
    with pytest.raises(DeniedError):
        check(method, path, {"guardrail": {"guardrail_name": "hisar-x"}, "policy_name": "hisar-x"}, RULES)


# KS adım 9a — yönetim geçidi kuralı: korumadan çıkış alanları ve `models` yalnızca guard-service çağıranında, yalnızca
# `guard-judge` amaçlı, tek müşteri modelli, kısa ömürlü, takıma bağlı anahtarda. guard-service başka işlem yapamaz.
JUDGE = {"team_id": "t1", "duration": "3600s", "key_alias": "acme/guard-judge-1a2b",
         "metadata": {"tenant_id": "x", "purpose": "guard-judge", "user_groups": [],
                      "opted_out_global_guardrails": ["hisar-koruma", "hisar-koruma-anlam"]},
         "models": ["hisar-qwen"]}


@pytest.mark.parametrize("path, body", [
    ("/key/generate", {"team_id": "t1", "metadata": {"opted_out_global_guardrails": ["hisar-koruma"]}}),
    ("/key/generate", {"team_id": "t1", "metadata": {"disable_global_guardrails": True}}),
    ("/key/generate", JUDGE),
    ("/key/generate", {k: v for k, v in JUDGE.items() if k != "models"}),
    ("/key/generate", {"team_id": "t1", "duration": "3600s", "metadata": {"tenant_id": "x", "purpose": "guard-judge"}}),
    ("/team/new", {"team_alias": "acme", "metadata": {"opted_out_global_guardrails": ["hisar-koruma"]}}),
    ("/team/new", {"team_alias": "acme", "metadata": {"disable_global_guardrails": True}}),
])
def test_portal_cannot_opt_out_of_guardrails(path, body):
    with pytest.raises(DeniedError):
        check("POST", path, body, RULES)


def test_guard_judge_key_passes_and_can_be_deleted():
    check_guard("POST", "/key/generate", JUDGE, RULES)
    check_guard("POST", "/key/generate", {**JUDGE, "metadata": {**JUDGE["metadata"], "disable_global_guardrails": True}},
                RULES)
    check_guard("POST", "/key/delete", {"keys": ["sk-eski"]}, RULES)


def _judge(**change):
    return {**JUDGE, **change}


@pytest.mark.parametrize("body", [
    _judge(models=["hisar-qwen", "hisar-qwen"]),                                  # iki model
    _judge(models=["hisar-bge"]),                                                 # müşteri modeli değil
    _judge(models=["dis-model"]),                                                 # katalog dışı
    _judge(models=[]),
    _judge(duration="3601s"),                                                     # çağrı anahtarı ömründen uzun
    _judge(duration="1h"),
    {k: v for k, v in JUDGE.items() if k != "duration"},                          # ömürsüz
    {k: v for k, v in JUDGE.items() if k != "team_id"},                           # takımsız
    _judge(team_id=""),
    _judge(metadata={**JUDGE["metadata"], "purpose": "portal-chat"}),            # amaç guard-judge değil
    _judge(metadata={k: v for k, v in JUDGE["metadata"].items() if k != "purpose"}),
    _judge(metadata={**JUDGE["metadata"], "user_groups": ["/yonetim"]}),         # grup taşımaz
    _judge(metadata={**JUDGE["metadata"], "manager": True}),                     # bilinmeyen üst veri
    _judge(user_id="kc-1"), _judge(max_budget=1), _judge(rpm_limit=1),
    _judge(object_permission={"mcp_servers": ["s1"]}), _judge(allowed_routes=["/key/generate"]),
    _judge(user_role="proxy_admin"), _judge(guardrails=[]),
])
def test_guard_judge_key_shape_is_strict(body):
    with pytest.raises(DeniedError):
        check_guard("POST", "/key/generate", body, RULES)


@pytest.mark.parametrize("method, path, body", [
    ("GET", "/team/list", None), ("GET", "/key/list", None), ("GET", "/key/info", None),
    ("POST", "/key/update", {"key": "k", "models": ["hisar-qwen"]}), ("POST", "/key/block", {"key": "k"}),
    ("POST", "/team/new", {"team_alias": "x"}), ("POST", "/team/update", {"team_id": "t"}),
    ("POST", "/model/new", DEPLOY), ("POST", "/model/delete", {"id": "x"}),
    # FREE_WRITES (teslim notu 1: guard belirteciyle reddedilir)
    ("POST", "/guardrails", {}), ("PUT", "/guardrails/g1", {}), ("DELETE", "/guardrails/g1", None),
    ("POST", "/guardrails/apply_guardrail", {}), ("POST", "/policies", {}), ("POST", "/policies/attachments", {}),
    ("POST", "/v1/mcp/server", {}), ("DELETE", "/v1/mcp/server/s1", None),
    ("POST", "/v1/mcp/server/s1/oauth-user-credential", {}),
    # MCP protokol yolu (teslim notu 1)
    ("POST", "/srv/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}), ("GET", "/srv/mcp", None),
    ("POST", "/key/delete", {"keys": ["k"], "key_aliases": ["a"]}),
])
def test_guard_caller_can_do_nothing_else(method, path, body):
    with pytest.raises(DeniedError):
        check_guard(method, path, body, RULES)


async def test_gateway_guard_token_only_judge_keys(monkeypatch):
    monkeypatch.setenv("LITELLM_MASTER_KEY", "sk-master")
    monkeypatch.setenv("LITELLM_ADMIN_TOKEN_PORTAL", "p" * 40)
    monkeypatch.setenv("LITELLM_ADMIN_TOKEN_GUARD", "g" * 40)
    from apps.litellm_admin import config, main
    config.get_admin_gate_settings.cache_clear()
    seen = []

    def upstream(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path, request.headers.get("authorization")))
        return httpx.Response(200, json={"key": "sk-judge"})

    monkeypatch.setattr(main, "build_rules", lambda *a: RULES)
    app = main.create_app(httpx.MockTransport(upstream))
    async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://gate") as c:
        guard, portal = {"Authorization": "Bearer " + "g" * 40}, {"Authorization": "Bearer " + "p" * 40}
        ok = await c.post("/key/generate", json=JUDGE, headers=guard)
        portal_judge = await c.post("/key/generate", json=JUDGE, headers=portal)
        free = await c.post("/guardrails", json={"guardrail": {}}, headers=guard)
        mcp = await c.post("/srv/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers=guard)
        listing = await c.get("/team/list", headers=guard)
    assert ok.status_code == 200
    assert [r.status_code for r in (portal_judge, free, mcp, listing)] == [403, 403, 403, 403]
    assert seen == [("POST", "/key/generate", "Bearer sk-master")]
    config.get_admin_gate_settings.cache_clear()



@pytest.mark.parametrize("backend", ["ollama", "vllm"])
def test_judge_model_names_share_the_gate_namespace(backend):
    """KS adım 10 (security doğrulaması): yargıç anahtarının `models` değeri (`ModelCatalog.name_of`, dışarıya görünen
    ad) ile 9a kuralının `customer_models`'ı (`build_rules`, gerçek `models.toml`) aynı ad uzayında: seçilebilen her
    yargıç modeli geçitten geçer, `models.toml` anahtarı geçmez."""
    from apps.litellm_admin.main import build_rules
    from hisar_core.config import INFRA_DIR
    from modules.inference.adapters.toml_catalog import catalog
    rules = build_rules(INFRA_DIR / "models.toml", backend)
    cat = catalog(INFRA_DIR / "models.toml", backend)
    choices = cat.judge_choices()
    assert choices
    for m in choices:
        name = cat.name_of(m.key)
        assert name in rules.customer_models
        check_guard("POST", "/key/generate", {**JUDGE, "models": [name]}, rules)
        if m.key != name:
            with pytest.raises(DeniedError):
                check_guard("POST", "/key/generate", {**JUDGE, "models": [m.key]}, rules)
