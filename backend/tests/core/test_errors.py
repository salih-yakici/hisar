"""Paylaşılan hata kataloğu ve iç servis hatasının aktarım kuralı (DZ4 adım 2, ADR-095; plan §B)."""
from __future__ import annotations

from hisar_core.errors import SHARED, AppError, Shared, relay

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
