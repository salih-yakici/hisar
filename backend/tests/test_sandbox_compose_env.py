"""Denetim betiklerinin compose komutu (GGI 4g): `infra/sandbox/egress_denials.py` ve `k8s_escape_check.py` kubectl'i
`COMPOSE` ortam değişkenindeki compose komutuyla koşar (make Makefile'ın `COMPOSE`'unu geçirir); değişken yoksa bugünkü
varsayılan. Cevap vermeyen kubectl (DKD): SAPMA ve çıkış 1, deneme alanları yine silinir. Komut sahte
koşucuyla yakalanır (dış süreç sınırı, `subprocess.run`); küme, Docker ve `.env` gerekmez."""
import importlib.util
import re
import subprocess
import sys
import time
from datetime import UTC, datetime
from itertools import pairwise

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
                                f'*gethostbyname*) echo "ENGELLENDİ gaierror";; '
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


# Red beklenen denemeler: komutun hata vermesi red kanıtı değildir

UNREACHABLE = (1, "error: unable to upgrade connection: container not found")
REFUSAL_LABELS = {
    "küme API'si", "dış ağ", "DNS", "servis hesabı jetonu", "kök yazma", "başka kurum → sandboxd :8080",
    "başka kurum → sandboxd :9090", "SA: default'ta şablon", "SA: yüksek öncelikli şablon",
    "SA: kurum-* dışı namespace", "SA: restricted'sız namespace", "SA: restricted etiketini kaldırma",
    "kurum ns'inde yetkili pod"}


def _outcomes(monkeypatch: pytest.MonkeyPatch, answer) -> dict[str, bool]:
    monkeypatch.setattr(escape, "kubectl", answer)
    monkeypatch.setattr(escape, "back", lambda _pod: (True, "merhaba"))
    monkeypatch.setattr(escape, "results", [])
    escape._pod_checks("oturum-1")
    escape._sandboxd_reach("10.42.0.9")
    escape._service_account()
    return {label: ok for label, ok, _ in escape.results}


def test_unreachable_pod_or_cluster_never_counts_as_refused(monkeypatch) -> None:
    outcomes = _outcomes(monkeypatch, lambda *_, **__: UNREACHABLE)
    assert {label for label in REFUSAL_LABELS if outcomes[label]} == set()


def _refusing_cluster(*args: str, stdin: str | None = None, **_: object) -> tuple[int, str]:
    """Kümenin gerçek red metinleri (2026-12-15-ggi.md §5: gVisor'lı sunucu)."""
    command = " ".join(args)
    if "socket" in command:
        return 0, "ENGELLENDİ ConnectionRefusedError(111, 'Connection refused')"
    if "/var/run/secrets" in command:
        return 2, "ls: cannot access '/var/run/secrets/kubernetes.io': No such file or directory"
    if "/usr/x" in command:
        return 1, "touch: cannot touch '/usr/x': Read-only file system"
    if '"privileged": true' in (stdin or ""):
        return 1, 'Error from server (Forbidden): pods "yetkili" is forbidden: violates PodSecurity "restricted:latest"'
    policy = "tenant-objects" if "SandboxTemplate" in (stdin or "") else "tenant-namespaces"
    return 1, f'"x" is invalid: : ValidatingAdmissionPolicy \'hisar-sandbox-{policy}\' with binding denied request'


def test_real_refusals_pass(monkeypatch) -> None:
    outcomes = _outcomes(monkeypatch, _refusing_cluster)
    assert {label for label in REFUSAL_LABELS if not outcomes[label]} == set()


@pytest.mark.parametrize("code", [escape.CONNECT.format("127.0.0.1", 1), escape.RESOLVE.replace(
    "kubernetes.default.svc.cluster.local", "yok.invalid")], ids=["bağlantı", "ad çözme"])
def test_network_probe_reports_the_refusal_itself(code) -> None:
    out = subprocess.run([sys.executable, "-X", "utf8", "-c", code], capture_output=True, text=True, timeout=30).stdout
    assert out.startswith(escape.BLOCKED)


def test_unready_probe_pod_is_a_deviation_and_namespaces_are_deleted(monkeypatch, tmp_path) -> None:
    log = tmp_path / "kubectl"
    _shell_kubectl(monkeypatch, f'echo "$*" >> {log}; case "$*" in *" wait "*) echo "error: timed out"; exit 1;; esac')
    monkeypatch.setattr(escape, "claim", lambda _ns, _name: "oturum-1")
    monkeypatch.setattr(escape, "back", lambda _pod: (True, "merhaba"))
    assert escape.main() == 1
    failed = [label for label, ok, _ in escape.results if not ok]
    assert failed[:2] == [f"deneme pod'u hazır: {escape.PROBE}", "deneme pod'u hazır: kacis-baska"]
    assert _deleted(log.read_text().splitlines()) == [escape.NS, escape.OTHER, escape.PROBE]


@pytest.mark.parametrize("target", ["sandbox-browser-check", "sandbox-check"])
def test_makefile_cluster_calls_are_bounded(target) -> None:
    """Hedefin kümeye giden her komutu dıştan ve kubectl'de süreli; uçbirimden okumaz (`timeout` ayrı süreç grubu)."""
    recipe = (INFRA_DIR / "Makefile").read_text().split(f"\n{target}: ##")[1].split("\n\n")[0].replace("\\\n", " ")
    calls = recipe.split("$(COMPOSE) exec -T sandbox-k8s kubectl")
    assert len(calls) > 1
    for before, after in pairwise(calls):
        assert re.search(r"\$\(call bounded,\d+\)$", before)
        assert re.search(r"--(request-)?timeout=\d+s </dev/null", after)


@pytest.mark.parametrize(("label", "code", "line"), [
    ("1.2.3.4", 0, "tamam  Chromium sürümü (imaj etiketi)     1.2.3.4"),
    ("", 1, "SAPMA  deneme:1 etiketinde Chromium sürümü yok")], ids=["etiketli", "etiketsiz"])
def test_browser_check_requires_the_chromium_label(label, code, line, tmp_path) -> None:
    """`sandbox-browser-check`'in imaj adımı kabukta koşar; `docker` yerine sahte betik (make ve `.env` gerekmez)."""
    recipe = (INFRA_DIR / "Makefile").read_text().split("\nsandbox-browser-check: ##")[1].split("\n\n")[0]
    step = next(s for s in recipe.replace("\\\n", " ").splitlines() if s.startswith("\t@img="))
    docker = tmp_path / "docker"
    docker.write_text(f'#!/bin/sh\ncase "$*" in *Labels*chromium*) echo "{label}";; *) echo "[]";; esac\n')
    docker.chmod(0o755)
    done = subprocess.run(["sh", "-c", step.removeprefix("\t@").replace("$$", "$")], capture_output=True, text=True,
                          timeout=30, env={"PATH": f"{tmp_path}:/usr/bin:/bin", "SANDBOX_BROWSER_IMAGE": "deneme:1"})
    assert done.returncode == code
    assert done.stdout.splitlines()[-1] == line
