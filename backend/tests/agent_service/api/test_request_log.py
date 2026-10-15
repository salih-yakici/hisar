"""ADR-016 + ANAYASA §7.7: istek logu kimlik ve kiracı taşır; anahtar, prompt, yanıt ASLA."""
import json
import logging

import httpx
import pytest

from hisar_core.log import JsonFormatter

from .test_chat_api import FakeLiteLLM, _app, _chat


@pytest.fixture
def litellm():
    return FakeLiteLLM()


def _lines(caplog) -> list[dict]:
    fmt = JsonFormatter("agent-service")
    return [json.loads(fmt.format(r)) for r in caplog.records]


async def test_request_log_has_ids_but_no_key_prompt_or_answer(litellm, caplog):
    caplog.set_level(logging.INFO)
    app = _app(litellm)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://a") as c,
    ):
        r = await c.post("/v1/chat/completions?debug=sk-sorgu-gizli", **_chat("sk-acme"))
    assert r.status_code == 200

    lines = _lines(caplog)
    access = [entry for entry in lines if entry["event"] == "http.request"]
    assert len(access) == 1
    entry = access[0]
    assert entry["request_id"] == r.headers["x-request-id"]
    assert entry["status"] == 200 and entry["path"] == "/v1/chat/completions"   # sorgu dizesi yok
    assert entry["tenant_id"]                                                   # kimlik çözülünce bağlandı

    dump = json.dumps(lines, ensure_ascii=False)
    for secret in ("sk-acme", "sk-sorgu-gizli", "Başkent", "Ankara"):
        assert secret not in dump, f"logda sızıntı: {secret}"


async def test_unhandled_error_is_logged_with_request_id_and_hidden_from_client(litellm, caplog):
    caplog.set_level(logging.INFO)
    app = _app(litellm)

    @app.get("/patla")
    async def patla():
        raise RuntimeError("iç ayrıntı: veritabanı parolası yanlış")

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://a") as c:
            r = await c.get("/patla")

    assert r.status_code == 500
    body = r.json()["error"]
    assert body["code"] == "internal_error" and "parola" not in r.text
    errors = [e for e in _lines(caplog) if e["event"] == "http.unhandled_error"]
    assert errors and errors[0]["request_id"] == body["request_id"]
    assert errors[0]["exc_type"] == "RuntimeError" and "in patla" in errors[0]["traceback"]   # çerçeveler korunur
    access = [e for e in _lines(caplog) if e["event"] == "http.request"]
    assert access[0]["status"] == 500 and access[0]["error_code"] == "internal_error"


async def test_app_error_code_lands_in_request_log(litellm, caplog):
    caplog.set_level(logging.INFO)
    app = _app(litellm)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://a") as c,
    ):
        r = await c.post("/v1/chat/completions", **_chat(None))
    assert r.status_code == 401
    access = [e for e in _lines(caplog) if e["event"] == "http.request"]
    assert access[0]["error_code"] == "missing_api_key" and "tenant_id" not in access[0]


async def test_metrics_use_route_template_and_no_tenant_label(litellm, caplog):
    caplog.set_level(logging.INFO)
    app = _app(litellm)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://a") as c,
    ):
        await c.post("/v1/chat/completions", **_chat("sk-acme"))
        await c.get("/olmayan/yol/12345")
        text = (await c.get("/metrics")).text

    series = [line for line in text.splitlines() if line.startswith("hisar_http_request_duration_seconds_count")]
    assert any('route="/v1/chat/completions"' in s and 'service="agent-service"' in s and 'status="200"' in s
               for s in series)
    assert any('route="unmatched"' in s for s in series)          # ham yol etikete girmez
    # Kayıt defteri süreç geneli (diğer servislerin testleri de yazar): yalnızca bu servisin serileri
    mine = [line for line in text.splitlines() if 'service="agent-service"' in line]
    assert mine and not [line for line in mine if "12345" in line.split("}")[0] or "tenant" in line]
    assert "sk-acme" not in text
    assert not [e for e in _lines(caplog) if e.get("path") == "/metrics"]   # kazıma loglanmaz


async def test_container_mode_hides_metrics_and_docs_from_main_app(litellm, monkeypatch, unused_tcp_port):
    """3. tur Z1, ikinci hat: proxy atlatılsa bile ana uygulamada /metrics, /docs, /openapi.json yok;
    metrikler ayrı iç portta."""
    from apps.agent_service.config import get_agent_settings

    monkeypatch.setenv("METRICS_PORT", str(unused_tcp_port))
    monkeypatch.setenv("EXPOSE_API_DOCS", "false")
    get_agent_settings.cache_clear()
    try:
        app = _app(litellm)
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://a") as c,
        ):
            for path in ("/metrics", "/docs", "/redoc", "/openapi.json"):
                assert (await c.get(path)).status_code == 404, path
            await c.get("/health")
            async with httpx.AsyncClient() as plain:
                text = (await plain.get(f"http://127.0.0.1:{unused_tcp_port}/metrics")).text
        assert "hisar_http_request_duration_seconds" in text
    finally:
        get_agent_settings.cache_clear()
