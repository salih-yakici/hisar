"""Ters proxy izin listesi ile portal-api sözleşmesi uyumlu mu (3. tur Z1).

Traefik yalnızca listedeki portal-api yollarını geçirir. Yeni uç eklenip liste güncellenmezse
uç dışarıdan 403 olur (E2E yakalar); kapalı kalması gereken bir yol listeye girerse (metrics,
docs, backchannel) bu test yakalar.
"""
import re
from pathlib import Path

from apps.portal_api.main import create_app

DYNAMIC = Path(__file__).resolve().parents[2] / "infra" / "traefik" / "dynamic.yml"
API_FACE = ("/v1/embed/", "/embed/v1/", "/v1/tasks/")   # çerezsiz, kendi kimliğiyle (gömme oturumu, imza)
MUST_STAY_CLOSED = ["/api/metrics", "/api/docs", "/api/redoc", "/api/openapi.json", "/api/auth/backchannel-logout"]


def _allow_rules() -> tuple[set[str], set[str]]:
    text = DYNAMIC.read_text()
    block = text[text.index("    portal-api:\n"): text.index("    portal-api-closed:")]
    return set(re.findall(r"\bPath\(`([^`]+)`\)", block)), set(re.findall(r"\bPathPrefix\(`([^`]+)`\)", block))


def _embed_rules() -> tuple[set[str], set[str]]:
    """api.* üzerindeki portal-api yüzü (ADR-020): gömme uçları ve görev olay tetiği (ADR-073), /api öneki yok."""
    text = DYNAMIC.read_text()
    block = text[text.index("    portal-embed:\n"): text.index("    litellm-public:")]
    return set(re.findall(r"\bPath\(`([^`]+)`\)", block)), set(re.findall(r"\bPathPrefix\(`([^`]+)`\)", block))


def _allowed(path: str, exact: set[str], prefixes: set[str]) -> bool:
    return path in exact or any(path.startswith(p) for p in prefixes)


def test_every_public_endpoint_is_routed():
    exact, prefixes = _allow_rules()
    schema_paths = create_app().openapi()["paths"]
    missing = []
    embed_exact, embed_prefixes = _embed_rules()
    for path in schema_paths:
        concrete = re.sub(r"\{[^}]+\}", "x", path)
        if path.startswith(API_FACE):
            if not _allowed(concrete, embed_exact, embed_prefixes):
                missing.append(path)
        elif not _allowed("/api" + concrete, exact, prefixes):
            missing.append(path)
    assert not missing, f"infra/traefik/dynamic.yml izin listesine ekle: {missing}"


def test_internal_paths_are_not_allowed():
    exact, prefixes = _allow_rules()
    leaked = [p for p in MUST_STAY_CLOSED if _allowed(p, exact, prefixes)]
    assert not leaked, f"izin listesinde olmaması gereken yol: {leaked}"


INTERNAL_ONLY = ["/api/voice/agent/phone-sessions"]   # iç ağdan (portal-api:8100) çağrılan uçlar; Traefik'te 403


def _router(text: str, name: str) -> str:
    """`    <ad>:` satırından bir sonraki yönlendiriciye (aynı girinti) kadar."""
    start = text.index(f"    {name}:\n")
    nxt = re.search(r"^    [\w-]+:\n", text[start + 1:], re.M)
    return text[start: start + 1 + nxt.start()] if nxt else text[start:]


def _priority(block: str) -> int:
    return int(re.search(r"^\s+priority: (\d+)$", block, re.M).group(1))


def test_internal_endpoints_are_denied_ahead_of_the_allow_list():
    """TEL (T7): telefon bileti ucu /api/voice/ önekiyle izin listesine düşer; yalnızca voice-agent iç ağdan çağırır.
    Tam yolu reddeden yönlendirici, yolu eşleyebilecek her portal-api yönlendiricisinden yüksek öncelikte."""
    text = DYNAMIC.read_text()
    closed = _router(text, "portal-api-internal-closed")
    assert sorted(re.findall(r"\bPath\(`([^`]+)`\)", closed)) == sorted(INTERNAL_ONLY)
    assert "PathPrefix" not in closed and "middlewares: [deny]" in closed
    assert "PORTAL_HOST" in closed
    for router in ("portal-api", "portal-api-stream", "portal-api-closed"):
        assert _priority(closed) > _priority(_router(text, router)), router
    exact, prefixes = _allow_rules()
    assert all(_allowed(p, exact, prefixes) for p in INTERNAL_ONLY)    # kural kalkarsa yol açık kalırdı


def test_embed_face_exposes_only_embed_paths():
    """api.* yüzünden yalnızca gömme ve görev tetiği uçları geçer; oturum çerezli uçlar (ör. /assistants) geçmez."""
    exact, prefixes = _embed_rules()
    assert all(p.startswith(API_FACE) for p in exact | prefixes), (exact, prefixes)
    assert all(p.endswith("/") for p in prefixes)
    text = DYNAMIC.read_text()
    block = text[text.index("    portal-embed:\n"): text.index("    litellm-public:")]
    assert "buffering" not in block.split("service:")[0].split("#")[0]   # akış (ADR-022); sınır uygulamada


def test_prefixes_end_with_slash():
    """PathPrefix(`/api/users`) /api/usersX ile de eşleşir (segmentsiz önek atlatması)."""
    _, prefixes = _allow_rules()
    assert all(p.endswith("/") for p in prefixes), prefixes


def test_stream_router_matches_only_chat_stream_paths():
    """Tamponsuz akış yönlendiricisi (portal-api-stream) yalnızca .../chat/stream yollarını almalı."""
    text = DYNAMIC.read_text()
    block = text[text.index("    portal-api-stream:\n"): text.index("    portal-api-closed:")]
    pattern = re.compile(re.search(r"PathRegexp\(`([^`]+)`\)", block).group(1))
    uid = "8f0e2c1a-1b2c-4d5e-8f90-123456789abc"
    for ok in (f"/api/assistants/{uid}/chat/stream", "/api/assistants/preview/chat/stream",
               f"/api/collections/{uid}/chat/stream", "/api/chat/stream"):
        assert pattern.match(ok), ok
    for bad in ("/api/metrics", "/api/playground/chat/stream", f"/api/assistants/{uid}/chat", "/api/assistants/x/chat/stream",
                "/api/documents/x/chat/stream", f"/api/assistants/{uid}/chat/stream/../../metrics", "/api/auth/me"):
        assert not pattern.match(bad), bad
    assert "buffering" not in block and "chat-body-limit" not in block


def _ops_rules() -> tuple[set[str], set[str]]:
    text = DYNAMIC.read_text()
    block = text[text.index("    ops-api:\n"): text.index("    ops-api-closed:")]
    return set(re.findall(r"\bPath\(`([^`]+)`\)", block)), set(re.findall(r"\bPathPrefix\(`([^`]+)`\)", block))


def test_ops_console_routes_match_ops_app_and_stay_narrow(monkeypatch):
    """ops.* (ADR-029): ops-api'nin her ucu yönlendirilir; iç yollar ve müşteri uçları kapalı; IP izin listesi var."""
    from apps.ops_api.config import get_ops_settings

    for name in ("KC_OPS_CLIENT_SECRET", "LITELLM_MASTER_KEY"):
        monkeypatch.setenv(name, "x")
    monkeypatch.setenv("OPS_DATABASE_URL", "postgresql+psycopg://x:y@localhost:1/x")
    monkeypatch.setenv("OPS_REDIS_URL", "redis://x@localhost:1/0")
    get_ops_settings.cache_clear()
    try:
        from apps.ops_api.main import create_ops_app
        paths = create_ops_app().openapi()["paths"]
    finally:
        get_ops_settings.cache_clear()
    exact, prefixes = _ops_rules()
    missing = [p for p in paths if not _allowed("/api" + re.sub(r"\{[^}]+\}", "x", p), exact, prefixes)]
    assert not missing, f"ops-api izin listesine ekle: {missing}"
    closed = MUST_STAY_CLOSED + ["/api/auth/me", "/api/users", "/api/collections"]
    assert not [p for p in closed if _allowed(p, exact, prefixes)]
    text = DYNAMIC.read_text()
    for router in ("    ops-api:\n", "    ops-portal:\n"):
        block = text[text.index(router):]
        assert "ops-ip-allow" in block.split("service:")[0], router



def test_ops_allowlist_reads_client_behind_trusted_waf():
    """SG F0.4 (B7): WAF arkasında kaynak WAF'ın iç adresi; liste istemciyi X-Forwarded-For'dan, güvenilen WAF'ları
    atlayarak okur. L4 geçişte (PROXY protokolü) bağlantı adresi zaten istemcidir, strateji eklenmez."""
    text = DYNAMIC.read_text()
    block = text[text.index("    ops-ip-allow:\n"): text.index("    chat-body-limit:")]
    assert '{{- if and (env "TRUSTED_PROXY_IPS") (ne (env "TRUSTED_PROXY_MODE") "proxy") }}' in block
    assert "ipStrategy:\n          excludedIPs:" in block and '(env "TRUSTED_PROXY_IPS")' in block


def test_agent_protocol_face_exposes_only_threads():
    """H20 adım 8e (K9): api.* üzerinde /agent yalnızca thread ve thread koşusu uçları; agent-service'in bütün
    /threads uçlarına ulaşır, iç uçlara (/runs, /assistants, /metrics) ulaşmaz."""
    from apps.agent_service.main import create_app as agent_app
    text = DYNAMIC.read_text()
    block = text[text.index("    agent-protocol-public:\n"): text.index("    rag-public:\n")]
    exact = set(re.findall(r"\bPath\(`([^`]+)`\)", block))
    prefixes = set(re.findall(r"\bPathPrefix\(`([^`]+)`\)", block))
    assert exact == {"/agent/threads"} and prefixes == {"/agent/threads/"} and "strip-agent" in block
    paths = [re.sub(r"\{[^}]+\}", "x", p) for p in agent_app().openapi()["paths"]]
    assert all(_allowed("/agent" + p, exact, prefixes) for p in paths if p.startswith("/threads"))
    for internal in ("/runs/wait", "/runs/stream", "/assistants/search", "/metrics", "/v1/runs"):
        assert not _allowed("/agent" + internal, exact, prefixes)
    assert "buffering" not in block


def test_rag_face_exposes_only_the_public_rag_api():
    """M2 adım 6: api.* üzerinde rag-service yalnızca genel RAG API'si (/v1/collections, /v1/documents, /v1/search);
    iç /search (servis belirteci) ve /health dışarı açılmaz. Uygulamanın bütün /v1 uçları yönlendirilir."""
    from apps.rag_service.main import create_app as rag_app
    text = DYNAMIC.read_text()
    block = text[text.index("    rag-public:\n"): text.index("    portal-embed:\n")]
    exact = set(re.findall(r"\bPath\(`([^`]+)`\)", block))
    prefixes = set(re.findall(r"\bPathPrefix\(`([^`]+)`\)", block))
    assert exact == {"/v1/collections", "/v1/documents", "/v1/search"} and prefixes == {"/v1/documents/"}
    paths = [re.sub(r"\{[^}]+\}", "x", p) for p in rag_app().openapi()["paths"]]
    assert all(_allowed(p, exact, prefixes) for p in paths if p.startswith("/v1/"))
    for internal in ("/search", "/health", "/metrics", "/docs"):
        assert not _allowed(internal, exact, prefixes)


def test_guard_face_exposes_only_the_public_guard_api():
    """KS (ADR-104): api.* üzerinde guard-service yalnızca `/v1/moderations` ve `/v1/guard/`; LiteLLM'in çağırdığı
    geçit ucu, iç uç (Dene) ve /health dışarı açılmaz. Uygulamanın bütün /v1 uçları yönlendirilir."""
    from apps.guard_service.main import create_app as guard_app
    text = DYNAMIC.read_text()
    block = text[text.index("    guard-public:\n"): text.index("    voice-public:\n")]
    exact = set(re.findall(r"\bPath\(`([^`]+)`\)", block))
    prefixes = set(re.findall(r"\bPathPrefix\(`([^`]+)`\)", block))
    assert exact == {"/v1/moderations"} and prefixes == {"/v1/guard/"} and "service: guard-service" in block
    paths = [re.sub(r"\{[^}]+\}", "x", p) for p in guard_app().openapi()["paths"]]
    assert all(_allowed(p, exact, prefixes) for p in paths if p.startswith("/v1/"))
    for internal in ("/beta/litellm_basic_guardrail_api", "/internal/check", "/health",
                     "/metrics", "/docs", "/v1/guardx"):
        assert not _allowed(internal, exact, prefixes), internal


def test_voice_face_exposes_only_the_public_speech_api():
    """ADR-088: api.* üzerinde voice-service yalnızca genel ses API'si; /health ve /metrics dışarı açılmaz, LiteLLM'in
    ses uçları (ör. /v1/audio/translations) bu süreçte yok. Uygulamanın bütün /v1 uçları yönlendirilir. Görüşme sonucu
    (GS, ADR-100; security şart 3): `/v1/audio/calls/` öneki yok, yalnızca iki yol — tek segmentli `/outcome` deseni."""
    from apps.voice_service.main import create_app as voice_app
    text = DYNAMIC.read_text()
    block = text[text.index("    voice-public:\n"): text.index("    litellm-closed:\n")]
    exact = set(re.findall(r"\bPath\(`([^`]+)`\)", block))
    prefixes = set(re.findall(r"\bPathPrefix\(`([^`]+)`\)", block))
    patterns = [re.compile(p) for p in re.findall(r"\bPathRegexp\(`([^`]+)`\)", block)]
    assert exact == {"/v1/audio/transcriptions", "/v1/audio/speech", "/v1/audio/voices", "/v1/audio/normalize",
                     "/v1/audio/detect", "/v1/audio/batches", "/v1/audio/calls/outcomes"}
    assert prefixes == {"/v1/audio/batches/"}                    # toplu iş alt yolları (SES S5); segmentli önek
    assert [p.pattern for p in patterns] == ["^/v1/audio/calls/[^/]+/outcome$"]

    def allowed(path: str) -> bool:
        return _allowed(path, exact, prefixes) or any(p.match(path) for p in patterns)
    paths = [re.sub(r"\{[^}]+\}", "x", p) for p in voice_app().openapi()["paths"] if p.startswith("/v1/")]
    assert paths and all(allowed(p) for p in paths)
    for internal in ("/health", "/metrics", "/docs", "/v1/audio/translations", "/v1/audio/calls/x",
                     "/v1/audio/calls/x/outcome/", "/v1/audio/calls/x/outcome/y", "/v1/audio/calls/a/b/outcome",
                     "/internal/voice/calls"):
        assert not allowed(internal), internal
    assert allowed("/v1/audio/calls/abc/outcome")                # bozuk kimlik uygulamanın 422'sini alır


def test_voice_agent_face_is_only_the_websocket():
    """SES S6: portal ana makinesinde voice-agent'a yalnızca /voice-agent/ws (giriş biletle); başka yol yok."""
    text = DYNAMIC.read_text()
    block = text[text.index("    voice-agent:\n"): text.index("    portal:\n")]
    assert set(re.findall(r"\bPath\(`([^`]+)`\)", block)) == {"/voice-agent/ws"}
    assert "PathPrefix" not in block and 'Host(`{{ env "PORTAL_HOST" }}`)' in block and "service: voice-agent" in block


def test_login_host_routes_tenant_realms_but_not_admin_or_master():
    """YT1: kurum realm'leri (t-<kısa ad>) giriş sunucusundan geçer; desen kurum realm'i tanımıyla aynı. Yönetim
    konsolu ve master kapalı (sunucuda kurum realm'ine giriş 403 veriyordu: yalnızca hisar / hisar-ops geçiyordu)."""
    from hisar_core.org_token import _REALM

    text = DYNAMIC.read_text()
    block = text[text.index("    keycloak-login:\n"): text.index("    keycloak-closed:")]
    regex = re.search(r"PathRegexp\(`([^`]+)`\)", block).group(1)
    assert regex.removeprefix("^/realms/").removesuffix("/") == _REALM.pattern.removeprefix("^").removesuffix("$")
    pattern = re.compile(regex)
    prefixes = re.findall(r"PathPrefix\(`([^`]+)`\)", block)

    def routed(path: str) -> bool:
        return bool(pattern.match(path)) or any(path.startswith(p) for p in prefixes)
    for ok in ("/realms/t-acme-corp-salih/protocol/openid-connect/auth", "/realms/t-yazgan/.well-known/x",
               "/realms/hisar/account", "/resources/x.css"):
        assert routed(ok), ok
    for bad in ("/admin/", "/admin/realms/t-acme/users", "/realms/master/protocol/openid-connect/token",
                "/realms/t-/x", "/realms/tacme/x", "/realms/t-acme", "/realms/T-ACME/x"):
        assert not routed(bad), bad
