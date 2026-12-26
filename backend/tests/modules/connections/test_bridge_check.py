"""ARC adım 4, köprü (`BridgeService`): son söz — onaysız bağlantı ve kapalı uç çalışmaz (G-P1, G-T5); gerçek kullanımdan
durum; "Şimdi denetle": yalnızca okuyan GET, örnekler kayıttan, süre bütçesi (G-T10), yanıt gövdesi dönmez."""
import asyncio
import logging

import httpx
import pytest
from httpx import ASGITransport, AsyncClient

from hisar_core.config import CoreSettings
from hisar_core.errors import AppError
from modules.connections.adapters.http_caller import HttpApiCaller
from modules.connections.domain.api_tools import manual_operation
from modules.connections.services import bridge as bridge_module
from modules.connections.services.bridge import BridgeService

from . import test_bridge as base
from .test_bridge import CONN, OTHER, PORTAL_TOKEN, TENANT, Limits, Store, mcp_session

DESC = "Personel numarasına göre kalan yıllık izin gününü getirir."
app = base.app                                                    # fikstür


def _op(name, method="get", kind=None, path=None, **param):
    return manual_operation({"method": method, "path": path or f"/{name}", "name": name, "description": DESC,
                             "kind": kind, "params": [{"name": "no", "in": "query", **param}] if param else []})


def _bridge(handler, **store):
    seen = []

    async def handle(request):
        seen.append(request.url.path.removeprefix("/api/"))
        out = handler(request)
        return await out if asyncio.iscoroutine(out) else out
    s = Store(**store)
    client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    return BridgeService(s, HttpApiCaller(client), Limits()), s, seen


@pytest.fixture
def ops(monkeypatch):
    def use(*listed):
        monkeypatch.setattr(base, "OPS", list(listed))
    return use


async def _refused(call):
    with pytest.raises(AppError) as e:
        await call
    return e.value.code, e.value.status


async def test_call_needs_active_connection_and_open_operation(ops):
    ops(_op("oku"), _op("yaz", "post"), _op("sil", "delete"))
    svc, _, seen = _bridge(lambda _: httpx.Response(200), active=False)
    assert await _refused(svc.call(TENANT, CONN, "oku", {})) == ("mcp_not_approved", 409)
    assert await _refused(svc.check(TENANT, CONN)) == ("mcp_not_approved", 409)
    assert len(await svc.tools(TENANT, CONN)) == 3                  # onaydan önce tools/list çalışır
    svc, store, seen2 = _bridge(lambda _: httpx.Response(200), closed=("oku", "yaz"))
    for name in ("oku", "yaz", "yok"):
        assert await _refused(svc.call(TENANT, CONN, name, {})) == ("not_found", 404)
    assert await _refused(svc.call(TENANT, CONN, "sil", {})) == ("mcp_destructive_tool_blocked", 422)
    assert await _refused(svc.call(TENANT, OTHER, "oku", {})) == ("not_found", 404)
    assert await _refused(svc.check(TENANT, OTHER)) == ("not_found", 404)
    assert await _refused(svc.try_read(TENANT, CONN, "yaz", {})) == ("api_call_invalid", 422)
    assert seen == seen2 == store.recorded == []
    assert (await svc.try_read(TENANT, CONN, "oku", {}))[1] is False      # deneme: açılmamış okuma ucu
    assert seen2 == ["oku"] and store.recorded == []


async def test_closed_operation_is_refused_over_mcp(app):
    app.state.bridge._store.closed = ("izin_bakiyesi",)
    async with app.state.mcp.run(), mcp_session(app) as session:
        out = await session.call_tool("izin_bakiyesi", {"no": "1001"})
    assert out.isError and "açık değil" in out.content[0].text and app.state.seen == []


@pytest.mark.parametrize(("answer", "expected"), [
    (200, "ok"), (401, "auth_failed"), (502, "unreachable"),
    (httpx.ReadTimeout("x"), "unreachable"), (httpx.ConnectError("x"), "unreachable"), (404, None)])
async def test_real_use_updates_health(ops, answer, expected):
    def handler(_):
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(answer)
    ops(_op("oku"), _op("yaz", "post"))
    svc, store, _ = _bridge(handler)
    for name in ("oku", "yaz"):
        await svc.call(TENANT, CONN, name, {})
    assert [(n, h.status, h.source, e) for n, h, e in store.recorded] == (
        [(n, expected, "use", 60) for n in ("oku", "yaz")] if expected else [])


async def test_failed_health_write_keeps_the_result(ops, caplog):
    ops(_op("oku"))
    svc, store, _ = _bridge(lambda _: httpx.Response(200, json={"GIZLI": 1}))
    store.broken = True
    with caplog.at_level(logging.INFO):
        text, error, _ = await svc.call(TENANT, CONN, "oku", {})
    assert "GIZLI" in text and error is False
    assert "api_bridge.health_not_recorded" in caplog.text and "GIZLI" not in caplog.text


async def test_check_calls_only_reading_get(ops, caplog):
    """Yazan, daraltılmış ve HEAD ucu çağrılmaz; zorunlu örneği olmayan çağrılmaz, nedeni döner; örnek kayıttan."""
    ops(_op("tamam", required=True, example="GIZLI-ORNEK"), _op("red"), _op("kotu"), _op("yaz", "post"),
        _op("sil", "delete"), _op("dar", kind="write"), _op("bas", "head"), _op("orneksiz", required=True),
        manual_operation({"method": "get", "path": "/p/{no}", "name": "kacan", "description": DESC,
                          "params": [{"name": "no", "in": "path", "example": ".."}]}))
    answers = {"tamam": 200, "red": 403, "kotu": 404}
    svc, store, seen = _bridge(lambda r: httpx.Response(answers[r.url.path.removeprefix("/api/")], text="GIZLI-GOVDE"),
                               closed=("tamam",))                    # kapalı okuma ucu da denetlenir
    with caplog.at_level(logging.DEBUG, "hisar"):
        done = await svc.check(TENANT, CONN)
    assert sorted(seen) == ["kotu", "red", "tamam"]
    assert (done.skipped, done.unfinished) == ({"orneksiz": "example_missing", "kacan": "example_invalid"}, 0)
    assert {n: (h.status, h.reason, h.source, e) for n, h, e in store.recorded} == {
        "tamam": ("ok", None, "check", 0), "red": ("auth_failed", "rejected", "check", 0),
        "kotu": ("unknown", "example_rejected", "check", 0)}
    assert "GIZLI" not in caplog.text and "GIZLI" not in repr(done)


async def test_check_budget_leaves_the_rest_untouched(ops, monkeypatch):
    """Uç başına süre toplam süredir; tam süresi verilemeyecek uç başlatılmaz ve kaydı değişmez."""
    async def hang(_):
        await asyncio.sleep(30)
        return httpx.Response(200)
    monkeypatch.setattr(bridge_module, "CHECK_BUDGET_S", 0.3)
    monkeypatch.setattr(bridge_module, "CHECK_CALL_MAX_S", 0.2)
    ops(*(_op(f"u{i}") for i in range(7)))
    svc, store, seen = _bridge(hang)
    done = await svc.check(TENANT, CONN)
    assert (len(seen), done.unfinished, len(store.recorded)) == (4, 3, 4)       # 4 eşzamanlı
    assert {(h.status, h.reason) for _, h, _ in store.recorded} == {("unreachable", "timeout")}


async def test_one_unexpected_failure_does_not_drop_the_others(ops, caplog):
    """Beklenmeyen hata (çağrıda ya da kayıtta) yalnızca o ucu düşürür: denenmemiş sayılır, içerik loglanmaz."""
    def handler(request):
        if request.url.path.endswith("bozuk"):
            raise RuntimeError("beklenmeyen")
        return httpx.Response(200, text="GIZLI-GOVDE")
    ops(_op("bozuk", example="GIZLI-ORNEK"), _op("bir"), _op("iki"))
    svc, store, _ = _bridge(handler)
    with caplog.at_level(logging.DEBUG, "hisar"):
        done = await svc.check(TENANT, CONN)
    assert (done.unfinished, sorted(n for n, _, _ in store.recorded)) == (1, ["bir", "iki"])
    assert "api_bridge.check_failed" in caplog.text
    store.broken = True
    assert (await svc.check(TENANT, CONN)).unfinished == 3
    assert "GIZLI" not in caplog.text


def test_budget_fits_the_portal_client():
    assert CoreSettings.model_fields["internal_http_timeout_s"].default > bridge_module.CHECK_BUDGET_S


async def test_check_endpoint_takes_no_arguments_and_returns_no_body(app):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://b") as c:
        url = f"/t/{TENANT}/c/{CONN}/check"
        assert (await c.post(url)).status_code == 401
        r = await c.post(url, json={"name": "talep_olustur", "arguments": {"body": {}}},
                         headers={"x-hisar-service-token": PORTAL_TOKEN})
    assert r.json() == {"skipped": {"izin_bakiyesi": "example_missing"}, "unfinished": 0}
    assert app.state.seen == []


async def test_check_goes_through_the_same_address_rule(ops):
    """B: adres kuralı denetimde de geçerli — https olmayan adrese istek gitmez."""
    ops(_op("oku"))
    svc, store, seen = _bridge(lambda _: httpx.Response(200))
    store.target_ = base.ApiTarget("http://169.254.169.254/api", "none", None, None, active=True)
    await svc.check(TENANT, CONN)
    assert seen == [] and store.recorded[0][1].status == "unknown"
