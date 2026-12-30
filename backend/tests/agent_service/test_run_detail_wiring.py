"""Koşu ayrıntısının kurulumu (KAY): yalnızca `RUN_DETAIL_ENABLED`'a bağlıdır, web araması kapalıyken de çalışır; iki
süreç de (agent-service, runs-worker) aynı kaydediciyi çalıştırıcıya verir."""
import ast
import logging
import secrets
from pathlib import Path
from types import SimpleNamespace

import pytest

from apps.agent_service.config import AgentSettings
from apps.agent_service.dependencies import build_runner
from apps.agent_service.wiring.infra import build_run_detail, build_web_search
from modules.harness.services.run_detail import RunDetailRecorder

BACKEND = Path(__file__).resolve().parents[2]


def settings(**over):
    return AgentSettings(**{"run_detail_enabled": True, "web_search_enabled": False,
                            "guard_service_url": "http://guard-service:8500",
                            "guard_service_token": secrets.token_urlsafe(24), **over})


def test_recorder_works_while_web_search_is_off():
    state = SimpleNamespace(sessions=object(), http=object(), agent_gate=object(), skills={}, harness=None,
                            limit_defaults={}, checkpointers=SimpleNamespace(store=object()))
    build_web_search(settings(), state)
    state.run_details = build_run_detail(settings(), state.http, state.sessions)
    assert state.web_search is None and isinstance(state.run_details, RunDetailRecorder)
    assert build_runner(state)._run_details is state.run_details


def test_installation_switch_closes_it():
    assert build_run_detail(settings(run_detail_enabled=False), object(), object()) is None
    assert AgentSettings.model_fields["run_detail_enabled"].default is False


@pytest.mark.parametrize("missing", ["guard_service_url", "guard_service_token"])
def test_missing_guard_setting_is_reported_by_name(missing, caplog):
    caplog.set_level(logging.WARNING)
    assert build_run_detail(settings(**{missing: None}), object(), object()) is None
    (record,) = [r for r in caplog.records if r.message == "agent.run_detail_not_configured"]
    assert record.missing == [missing.upper()]


@pytest.mark.parametrize("entry", ["main.py", "runs_worker.py"])
def test_both_processes_build_it_outside_the_web_search_setup(entry):
    tree = ast.parse((BACKEND / "apps/agent_service" / entry).read_text(encoding="utf-8"))
    targets = [ast.unparse(n.targets[0]) for n in ast.walk(tree) if isinstance(n, ast.Assign)
               and isinstance(n.value, ast.Call) and ast.unparse(n.value.func) == "build_run_detail"]
    assert [t.rpartition(".")[2] for t in targets] == ["run_details"]
