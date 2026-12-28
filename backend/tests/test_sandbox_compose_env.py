"""Denetim betiklerinin compose komutu (GGI 4g): `infra/sandbox/egress_denials.py` ve `k8s_escape_check.py` kubectl'i
`COMPOSE` ortam değişkenindeki compose komutuyla koşar (make Makefile'ın `COMPOSE`'unu geçirir); değişken yoksa bugünkü
varsayılan. Cevap vermeyen kubectl (DKD): SAPMA ve çıkış 1, deneme alanları yine silinir. Komut sahte koşucuyla yakalanır (dış süreç sınırı, `subprocess.run`); küme, Docker ve `.env` gerekmez."""
import importlib.util
import subprocess
import sys
import time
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


def _shell_kubectl(monkeypatch: pytest.MonkeyPatch, script: str) -> None:
    """Gerçek süreç: kubectl'in yerine kabuk betiği (`$*` kubectl'in değişkenleri)."""
    monkeypatch.setattr(escape, "compose_exec", lambda: ["sh", "-c", script, "sh"])
    monkeypatch.setattr(escape, "results", [])


def test_kubectl_limit_outlasts_the_longest_wait() -> None:
    assert escape.KUBECTL_TIMEOUT_S > escape.READY_WAIT_S


def test_stalled_kubectl_is_not_an_exit_code(monkeypatch: pytest.MonkeyPatch) -> None:
    _shell_kubectl(monkeypatch, "exec sleep 30")
    monkeypatch.setattr(escape, "KUBECTL_TIMEOUT_S", 0.2)
    started = time.monotonic()
    with pytest.raises(escape.KubectlStalledError, match="ls /var/run/secrets"):
        escape.kubectl("exec", "p", "--", "ls", "/var/run/secrets")
    assert time.monotonic() - started < 10


def _stall_at_token_check(monkeypatch: pytest.MonkeyPatch, tmp_path, *, on_delete: str = "") -> list[str]:
    """Servis hesabı jetonu denemesi (`code != 0` = tamam) takılır; koşulan kubectl komutları döner."""
    log = tmp_path / "kubectl"
    _shell_kubectl(monkeypatch, f'echo "$*" >> {log}; case "$*" in *secrets/kubernetes.io*) exec sleep 30;; '
                                f'*"delete namespace {escape.NS} "*) {on_delete or ":"};; esac')
    monkeypatch.setattr(escape, "KUBECTL_TIMEOUT_S", 2.0)
    monkeypatch.setattr(escape, "DELETE_TIMEOUT_S", 2.0)
    monkeypatch.setattr(escape, "claim", lambda _ns, _name: "oturum-1")
    assert escape.main() == 1
    return log.read_text().splitlines()


def _deleted(commands: list[str]) -> list[str]:
    return [c.split()[3] for c in commands if c.startswith("kubectl delete ")]


def test_stall_is_a_named_deviation_and_namespaces_are_deleted(monkeypatch, tmp_path, capsys) -> None:
    commands = _stall_at_token_check(monkeypatch, tmp_path)
    label, ok, detail = escape.results[-1]
    assert (label, ok) == ("kubectl takıldı (son biten: DNS)", False)
    assert "secrets/kubernetes.io" in detail
    assert not any("touch" in c for c in commands)                       # denetim orada durur
    assert _deleted(commands) == [escape.NS, escape.OTHER, escape.PROBE]
    assert "SAPMA  kubectl takıldı (son biten: DNS)" in capsys.readouterr().out


def test_stalled_delete_does_not_skip_the_others(monkeypatch, tmp_path) -> None:
    commands = _stall_at_token_check(monkeypatch, tmp_path, on_delete="exec sleep 30")
    assert _deleted(commands) == [escape.NS, escape.OTHER, escape.PROBE]
    assert escape.results[-1][:2] == (f"silinemedi: {escape.NS}", False)


def test_failed_setup_still_deletes_namespaces(monkeypatch, tmp_path) -> None:
    log = tmp_path / "kubectl"
    _shell_kubectl(monkeypatch, f'echo "$*" >> {log}; cat >/dev/null; echo olmadı; exit 1')
    with pytest.raises(SystemExit, match="olmadı"):
        escape.main()
    assert _deleted(log.read_text().splitlines()) == [escape.NS, escape.OTHER, escape.PROBE]
