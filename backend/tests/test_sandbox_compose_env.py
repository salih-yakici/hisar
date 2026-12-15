"""Denetim betiklerinin compose komutu (GGI 4g): `infra/sandbox/egress_denials.py` ve `k8s_escape_check.py` kubectl'i
`COMPOSE` ortam değişkenindeki compose komutuyla koşar (make Makefile'ın `COMPOSE`'unu geçirir); değişken yoksa bugünkü
varsayılan. Komut sahte koşucuyla yakalanır (dış süreç sınırı, `subprocess.run`); küme, Docker ve `.env` gerekmez."""
import importlib.util
import subprocess
import sys
from datetime import UTC, datetime

import pytest

from hisar_core.config import INFRA_DIR

GIVEN = "docker compose -p hisar --env-file /x/.env -f /x/compose.yml"
DEFAULT = ["docker", "compose", "--env-file", ".env", "-f", "compose.yml"]
EXEC = ["exec", "-T", "sandbox-k8s", "kubectl"]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, INFRA_DIR / "sandbox" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


denials = _load("egress_denials")
escape = _load("k8s_escape_check")


@pytest.fixture
def runs(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Sahte koşucu: kurulan komutu kaydeder, başarılı boş çıktı döner."""
    seen: list[list[str]] = []

    def fake_run(cmd: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        seen.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    return seen


def _egress_command(runs: list[list[str]]) -> list[str]:
    assert denials._read_logs(datetime(2026, 12, 15, tzinfo=UTC)) == (0, "")
    return runs[-1]


def _escape_command(runs: list[list[str]]) -> list[str]:
    assert escape.kubectl("get", "namespaces") == (0, "")
    return runs[-1]


@pytest.mark.parametrize("command", [_egress_command, _escape_command], ids=["egress_denials", "k8s_escape_check"])
def test_compose_from_env(command, runs, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COMPOSE", GIVEN)
    cmd = command(runs)
    assert cmd[:len(GIVEN.split()) + len(EXEC)] == [*GIVEN.split(), *EXEC]


@pytest.mark.parametrize("command", [_egress_command, _escape_command], ids=["egress_denials", "k8s_escape_check"])
def test_compose_default_without_env(command, runs, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("COMPOSE", raising=False)
    cmd = command(runs)
    assert cmd[:len(DEFAULT) + len(EXEC)] == [*DEFAULT, *EXEC]
