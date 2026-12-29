"""Yük denemesinin ve sessiz bağlantı denemesinin karar kısımları (CAK adım 6): günlük ve pod örneği okuma, "yetersiz"
ile "koptu" ayrımı. Küme, Docker ve ağ gerekmez."""
import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta

import pytest

from hisar_core.config import INFRA_DIR


def _load(folder: str, name: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.syspath_prepend(str(INFRA_DIR / folder))
    spec = importlib.util.spec_from_file_location(name, INFRA_DIR / folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def check(monkeypatch):
    return _load("sandbox", "load_check", monkeypatch)


@pytest.fixture
def silent(monkeypatch):
    return _load("scripts", "silent_stream_check", monkeypatch)


def _lines(*events: dict) -> str:
    return "\n".join(["düz metin satırı", *(json.dumps(e) for e in events)])


def test_open_failures_by_reason(check):
    events = check.log_events(_lines({"event": "sandbox.open_failed", "reason": "not_ready"},
                                     {"event": "sandbox.opened"}, {"event": "sandbox.open_failed", "reason": "error"}))
    assert check.open_failures(events) == {"not_ready": 1, "error": 1}


def test_full_answers_by_scope(check):
    events = check.log_events(_lines({"event": "sandbox.full", "scope": "tenant"}, {"event": "sandbox.opened"},
                                     {"event": "sandbox.full", "scope": "platform"},
                                     {"event": "sandbox.full", "scope": "tenant"}))
    assert check.full_answers(events) == {"tenant": 2, "platform": 1}


def test_quota_refusals_count_pods_of_this_namespace_only(check):
    full = "pods \"x\" is forbidden: exceeded quota: sandbox, requested: pods=1, used: pods=37, limited: pods=37"
    events = check.log_events(_lines(
        {"namespace": "kurum-a", "name": "p1", "error": full}, {"namespace": "kurum-a", "name": "p1", "error": full},
        {"namespace": "kurum-b", "name": "p2", "error": full},
        {"namespace": "kurum-a", "name": "p3", "error": "exceeded quota: sandbox, requested: limits.cpu=100m"}))
    assert check.quota_refusals(events, "kurum-a") == {"p1"}


def test_unreadable_claims_are_not_zero(check, monkeypatch):
    monkeypatch.setattr(check, "kubectl", lambda *_, **__: (1, "error"))
    assert check.areas_left("kurum-a") is None
    monkeypatch.setattr(check, "kubectl", lambda *_, **__: (0, "sandboxclaim.x/s-1\nWarning: eski"))
    assert check.areas_left("kurum-a") == 1


def test_pod_leaving_time_is_measured_from_the_delete_request(check):
    pods, asked = check.Pods("kurum-a"), datetime(2026, 12, 29, 12, 0, tzinfo=UTC)
    leaving = {"metadata": {"name": "p", "deletionGracePeriodSeconds": 30,
                            "deletionTimestamp": (asked + timedelta(seconds=30)).isoformat()}}
    pods.sample([leaving, {"metadata": {"name": "q"}}], asked + timedelta(seconds=1))
    pods.sample([{"metadata": {"name": "q"}}], asked + timedelta(seconds=6))
    assert pods.peak == 2 and pods.gone_s == [6.0]


@pytest.mark.parametrize(("result", "stream", "ok"), [
    ({"status": 200, "gap_s": 250.0, "body": b'{"status": "completed"}'}, False, True),
    ({"status": 200, "gap_s": 100.0, "body": b'{"status": "completed"}'}, False, False),      # sessizlik yetersiz
    ({"status": 200, "gap_s": 250.0, "body": b"<html>WAF</html>"}, False, False),
    ({"status": 0, "gap_s": 180.0, "broke": "RemoteDisconnected"}, False, False),
    ({"status": 200, "gap_s": 60.0, "body": b"event: run.completed\n"}, True, True),
    ({"status": 200, "gap_s": 60.0, "body": b"event: run.step\n"}, True, False),               # yarım akış
])
def test_silent_connection_verdict(silent, result, stream, ok):
    assert silent.verdict("istek", silent.Result(**result), stream=stream) is ok
