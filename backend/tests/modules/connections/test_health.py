"""ARC sonuç tablosu (saf): yanıt / hata / geçit sonucu → durum; denetlenebilir uç; REST bağlantısının türetilen durumu."""
import pytest

from modules.connections.contract import Health, HealthSource, HealthStatus
from modules.connections.domain import health
from modules.connections.domain.api_tools import manual_operation

CHECK = HealthSource.CHECK
DESC = "Personel numarasına göre kalan yıllık izin gününü getirir."


def _op(method="get", kind=None, **param):
    return manual_operation({"method": method, "path": "/x", "name": "x", "description": DESC, "kind": kind,
                             "params": [{"name": "no", "in": "query", **param}] if param else []})


@pytest.mark.parametrize(("status", "ms", "expected"), [
    (200, 3000, ("ok", None)), (204, 1, ("ok", None)), (200, 3001, ("slow", None)),
    (401, 5, ("auth_failed", "rejected")), (403, 9000, ("auth_failed", "rejected")),
    (500, 5, ("unreachable", "server_error")), (503, 5, ("unreachable", "server_error")),
    (301, 5, None), (400, 5, None), (404, 5, None), (429, 5, None)])
def test_response_table(status, ms, expected):
    got = health.of_response(status, ms, 3000, CHECK)
    assert (got and (got.status, got.reason)) == expected
    assert got is None or (got.latency_ms, got.source) == (ms, "check")


@pytest.mark.parametrize(("code", "expected"), [
    ("api_timeout", ("unreachable", "timeout")), ("api_unreachable", ("unreachable", "connect_failed")),
    ("api_call_invalid", None)])
def test_failure_table(code, expected):
    got = health.of_failure(code, 5, CHECK)
    assert (got and (got.status, got.reason)) == expected


@pytest.mark.parametrize(("outcome", "ms", "expected"), [
    ("ok", 5, ("ok", None)), ("ok", 3001, ("slow", None)), ("auth_required", 5, ("auth_failed", "rejected")),
    ("forbidden", 5, ("auth_failed", "rejected")), ("timeout", 5, ("unreachable", "timeout")),
    ("unreachable", 5, ("unreachable", "connect_failed")), ("upstream_error", 5, ("unreachable", "server_error")),
    ("internal", 5, None), ("yeni_durum", 5, None)])
def test_gateway_table(outcome, ms, expected):
    got = health.of_gateway(outcome, ms, 3000)
    assert (got and (got.status, got.reason)) == expected


def test_only_reading_get_is_checkable():
    assert health.checkable(_op())
    assert not any(health.checkable(o) for o in (_op("head"), _op("post"), _op("delete"), _op(kind="write"),
                                                 _op(kind="destructive")))
    assert health.missing_example(_op(required=True)) and not health.missing_example(_op(required=False))
    ready = _op(required=True, type="boolean", example=False)
    assert not health.missing_example(ready) and health.samples(ready) == {"no": False}


def test_worst_ignores_untried():
    def h(s):
        return Health(HealthStatus(s))
    assert health.worst([]) == health.worst([h("unknown")]) == Health()
    assert health.worst([h("ok"), h("unknown"), h("slow")]).status == "slow"
    assert health.worst([h("slow"), h("auth_failed")]).status == "auth_failed"
    assert health.worst([h("auth_failed"), h("ok"), h("unreachable")]).status == "unreachable"
