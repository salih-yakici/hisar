"""Paylaşılan hata kataloğu ve iç servis hatasının aktarım kuralı (DZ4 adım 2, ADR-095; plan §B)."""
from __future__ import annotations

import logging

import httpx
from fastapi import FastAPI

from hisar_core.errors import SHARED, AppError, Shared, install, relay

ALLOW = {"sandbox_busy": 429, "validation_error": 422}


def _body(code: object, message: object = "Meşgul", details: object = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details}}


def test_shared_code_takes_status_and_default_message_from_the_catalog():
    e = AppError.shared(Shared.GATEWAY_UNAVAILABLE)
    assert (e.code, e.status, e.message) == ("gateway_unavailable", 502, SHARED[Shared.GATEWAY_UNAVAILABLE][1])
    assert type(e.code) is str
    e = AppError.shared(Shared.NOT_FOUND, "Konuşma bulunamadı", [{"field": "id", "issue": "missing"}])
    assert (e.code, e.status, e.message, e.details) == ("not_found", 404, "Konuşma bulunamadı",
                                                        [{"field": "id", "issue": "missing"}])
    assert set(SHARED) == set(Shared)


def test_allowed_code_is_relayed_with_the_table_status():
    e = relay(409, _body("sandbox_busy"), "sandbox_unavailable", ALLOW)       # yukarının durumu kullanılmaz
    assert (e.code, e.status, e.message) == ("sandbox_busy", 429, "Meşgul")


def test_unknown_code_unreadable_body_and_server_errors_fall_back_to_502():
    for status, body in ((400, _body("internal_thing")), (422, None), (400, {"error": "x"}), (409, _body(["x"])),
                         (503, _body("sandbox_busy")), (500, _body("validation_error"))):
        e = relay(status, body, "sandbox_unavailable", ALLOW)
        assert (e.code, e.status) == ("sandbox_unavailable", 502), (status, body)


def test_message_is_cut_and_details_are_filtered():
    long = "x" * 700
    details = [{"field": "rule", "issue": "TCKN"}, {"field": "a b", "issue": "x"}, {"field": "f"}, "metin",
               {"field": "body.query", "issue": "string_too_long", "input": "gizli"}]
    e = relay(422, _body("validation_error", long, details), "sandbox_unavailable", ALLOW)
    assert len(e.message) == 600                      # kurumun ret metni (≤ 500) kesilmez (KYR)
    assert e.details == [{"field": "rule", "issue": "TCKN"}, {"field": "body.query", "issue": "string_too_long"}]


def test_tenant_refusal_up_to_600_is_relayed_whole():
    text = "y" * 600
    assert relay(400, _body("validation_error", text), "sandbox_unavailable", ALLOW).message == text


async def _get(path: str) -> httpx.Response:
    app = FastAPI()
    install(app, "test")
    write = [{"field": "write", "issue": "done"}]

    @app.get("/yazildi")
    async def written():
        raise AppError("empty_answer", 502, "Boş cevap", write, no_retry=True)

    @app.get("/sonradan")
    async def marked():
        exc = AppError.shared(Shared.GATEWAY_UNAVAILABLE)
        exc.no_retry = True
        raise exc

    @app.get("/sade")
    async def plain():
        raise AppError("empty_answer", 502, "Boş cevap")

    @app.get("/beklenmeyen")
    async def unexpected():
        try:
            raise RuntimeError("iç ayrıntı")
        except RuntimeError as exc:
            raise AppError("internal_error", 500, "Beklenmeyen bir hata oluştu", write, no_retry=True) from exc

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        return await c.get(path)


async def test_no_retry_error_tells_the_client_library_and_keeps_code_and_status():
    """CY2 Y7: yazma yapılmış isteğin hatası kendi koduyla döner; istemci kütüphanesi kendiliğinden yinelemez."""
    r = await _get("/yazildi")
    assert (r.status_code, r.headers["x-should-retry"]) == (502, "false")
    assert r.json()["error"]["code"] == "empty_answer"
    assert r.json()["error"]["details"] == [{"field": "write", "issue": "done"}]
    r = await _get("/sonradan")
    assert (r.status_code, r.headers["x-should-retry"]) == (502, "false")
    r = await _get("/sade")
    assert r.status_code == 502 and "x-should-retry" not in r.headers and "details" not in r.json()["error"]


async def test_unexpected_error_with_no_retry_is_still_logged(caplog):
    caplog.set_level(logging.ERROR)
    r = await _get("/beklenmeyen")
    assert (r.status_code, r.json()["error"]["code"], r.headers["x-should-retry"]) == (500, "internal_error", "false")
    assert "iç ayrıntı" not in r.text
    logged = [x for x in caplog.records if x.getMessage() == "http.unhandled_error"]
    assert len(logged) == 1 and logged[0].exc_info[0] is RuntimeError
