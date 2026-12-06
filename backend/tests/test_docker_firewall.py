"""GH adım 3: güvenlik duvarı (infra/host/docker-firewall.sh) önce bütün değerleri okur, zinciri tek
`iptables-restore --noflush` ile değiştirir; ayar eksikse hiçbir değiştirici çağrı yok (fail-open değil). Kök ve
iptables olmadan: sahte iptables / iptables-restore / ip / systemctl / python3 (gerçeğine geçer) PATH'in başında;
gerçek infra/.env hiç okunmaz (HERE source'tan sonra tmp_path'e çevrilir). Gerçek iptables atomikliği plan › Deneme."""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from hisar_core.config import INFRA_DIR

SCRIPT = INFRA_DIR / "host" / "docker-firewall.sh"
# model köprüsünün adı üretilen compose'dan (gpu_compose.py MODELS_BRIDGE); betikteki değişmez bununla eşit olmalı
BRIDGE = yaml.safe_load((INFRA_DIR / "compose.gpu.models.yml").read_text(encoding="utf-8"))[
    "networks"]["models"]["driver_opts"]["com.docker.network.bridge.name"]
MODELS_DROP = f"-A HISAR-FW -i {BRIDGE} ! -o {BRIDGE} -j DROP"
APP_HOST = "10.0.0.10"
# a açık (state yazılmamış), b açık, c beklemede (portu açık kalır: açılınca güvenlik duvarı turu gerekmez), d emekli
MODELS = ('[vllm.models."a"]\nport = 8001\n[vllm.models."b"]\nstate = "active"\nport = 8003\n'
          '[vllm.models."c"]\nstate = "standby"\nport = 8005\n[vllm.models."d"]\nstate = "retired"\nport = 8009\n')
MUTATING = {"-N", "-F", "-A", "-I", "-D", "-X", "-R", "-E", "-P"}
FAKES = {
    "iptables": 'echo "iptables $*" >> "$LOG"\n'
                'if [[ "$*" == "-w 5 -C DOCKER-USER -j HISAR-FW" ]]; then exit "${JUMP:-0}"; fi\nexit 0\n',
    "iptables-restore": 'echo "iptables-restore $*" >> "$LOG"\ncat > "$RESTORE_IN"\nexit "${RESTORE_RC:-0}"\n',
    "ip": 'echo "default via 10.0.0.1 dev eth0"\n',
    "systemctl": 'echo "systemctl $*" >> "$LOG"\n',
}


@pytest.fixture
def fw(tmp_path):
    """(koşum, kök) — koşum(komut, **ortam) → (çıkış, günlük satırları, restore girdisi, çıktı, python3 çağrıları)."""
    root = tmp_path / "infra"
    (root / "gpu").mkdir(parents=True)
    shutil.copy(INFRA_DIR / "gpu" / "model_states.py", root / "gpu")       # port süzgeci (GPU paketinde de)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    real_python = shutil.which("python3")
    fakes = {**FAKES, "python3": f'echo "python3" >> "$PYLOG"\nexec {real_python} "$@"\n'}
    for name, body in fakes.items():
        (bindir / name).write_text("#!/bin/bash\n" + body)
        (bindir / name).chmod(0o755)
    log, restore_in, pylog = tmp_path / "calls.log", tmp_path / "restore.in", tmp_path / "python.log"

    def run(command: str, **env: str) -> tuple[int, list[str], str, str, int]:
        for path in (log, restore_in, pylog):
            path.write_text("")
        script = f'source "{SCRIPT}"\nHERE="{root}"\nUNIT="{root}/unit"\n{command}\n'
        done = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=60, cwd=tmp_path,
                              env={"PATH": f"{bindir}:{os.environ['PATH']}", "HOME": str(tmp_path), "LOG": str(log),
                                   "RESTORE_IN": str(restore_in), "PYLOG": str(pylog), **env})
        return (done.returncode, log.read_text().splitlines(), restore_in.read_text(), done.stdout + done.stderr,
                len(pylog.read_text().splitlines()))
    return run, root


def _gpu_ready(root: Path) -> None:
    (root / ".env.gpu").write_text(f"APP_HOST_IP={APP_HOST}   # uygulama sunucusu\n")
    (root / "models.toml").write_text(MODELS)


def _mutations(calls: list[str]) -> list[str]:
    """Doğrudan zinciri değiştiren çağrılar (iptables-restore dahil)."""
    return [c for c in calls if c.startswith("iptables-restore") or MUTATING & set(c.split()[1:])]


@pytest.mark.parametrize("case", ["gpu_no_app_host", "gpu_no_env", "gpu_broken_models", "gpu_no_models",
                                  "gpu_unknown_state", "app_no_env"])
def test_missing_setting_changes_nothing(fw, case):
    """Bozuk models.toml şart 2'nin kırmızı örneği: `for` kelime listesinde ikame kalsaydı yalnızca 9100 9400 12345
    ile iptables-restore çağrılırdı (vLLM portları açık). Bilinmeyen model durumu da açık / kapalı sayılmaz, durur."""
    run, root = fw
    _gpu_ready(root)
    if case == "gpu_no_app_host":
        (root / ".env.gpu").write_text("HOST_IP=10.0.0.20\n")
    elif case == "gpu_no_env":
        (root / ".env.gpu").unlink()
    elif case == "gpu_broken_models":
        (root / "models.toml").write_text("[vllm.models.\nport = \n")
    elif case == "gpu_no_models":
        (root / "models.toml").unlink()
    elif case == "gpu_unknown_state":
        (root / "models.toml").write_text(MODELS + '[vllm.models."e"]\nstate = "maintenance"\nport = 8010\n')
    role = "app" if case.startswith("app") else "gpu"
    rc, calls, restore, out, _ = run(f"apply {role}")
    assert rc != 0 and "zincir değişmedi" in out, out
    assert _mutations(calls) == [] and restore == ""


@pytest.mark.parametrize(("jump", "inserted"), [("1", True), ("0", False)])
def test_rules_replace_the_chain_in_one_restore(fw, jump, inserted):
    run, root = fw
    _gpu_ready(root)
    rc, calls, restore, out, python_calls = run("apply gpu", JUMP=jump)
    assert rc == 0, out
    assert [c for c in calls if c.startswith("iptables-restore")] == ["iptables-restore -w 5 --noflush"]
    checks = [c for c in calls if c.startswith("iptables ") and ("-C" in c.split() or "-L DOCKER-USER" in c)]
    assert len(checks) == 2 and all(c.startswith("iptables -w 5 ") for c in checks), checks
    assert [c for c in _mutations(calls) if not c.startswith("iptables-restore")] == []
    lines = [line for line in restore.splitlines() if line]
    assert lines[:2] == ["*filter", ":HISAR-FW - [0:0]"] and lines[-1] == "COMMIT"
    rules = [line for line in lines if line.startswith("-A HISAR-FW")]
    assert rules[0] == "-A HISAR-FW -m conntrack --ctstate ESTABLISHED,RELATED -j RETURN"
    assert rules[-1] == "-A HISAR-FW -j RETURN"
    for port in ("8001", "8003", "8005", "9100", "9400", "12345"):
        allow = f"-A HISAR-FW -i eth0 -p tcp -s {APP_HOST} -m conntrack --ctorigdstport {port} -j RETURN"
        drop = f"-A HISAR-FW -i eth0 -p tcp -m conntrack --ctorigdstport {port} -j DROP"
        assert rules.index(allow) + 1 == rules.index(drop), port
    assert ("-I DOCKER-USER 1 -j HISAR-FW" in lines) is inserted
    summary = [line[2:] for line in lines if line.startswith("# ")]
    ports = [f"{p} ← {APP_HOST}" for p in ("8001", "8003", "8005", "9100", "9400", "12345")]
    assert summary == [f"{BRIDGE} → dışarı yeni bağlantı yok (vLLM, VS)", *ports]
    assert "8009" not in restore                                     # emekli modelin portu kapalı
    assert [line.strip() for line in out.splitlines() if "←" in line] == ports
    assert [line.strip() for line in out.splitlines() if "→ dışarı" in line] == summary[:1]
    assert python_calls == 1                                         # port hesabı tek (chain_rules bir kez)


def test_gpu_models_bridge_has_no_new_outbound(fw):
    """VS: model köprüsünden dışarı yeni bağlantı DROP — yanıtlar geçsin diye ESTABLISHED'dan sonra, kural
    zincirin sonuna düşmesin diye son RETURN'dan önce; köprü adı compose'daki adla aynı (ad kayarsa kural boşa
    düşer). Gelen kurallar `-i <dış arayüz>` olduğundan etkilenmez."""
    run, root = fw
    _gpu_ready(root)
    rc, _, restore, out, _ = run("apply gpu")
    assert rc == 0, out
    rules = [line for line in restore.splitlines() if line.startswith("-A HISAR-FW")]
    assert rules.count(MODELS_DROP) == 1, rules
    established = rules.index("-A HISAR-FW -m conntrack --ctstate ESTABLISHED,RELATED -j RETURN")
    assert established < rules.index(MODELS_DROP) < len(rules) - 1 and rules[-1] == "-A HISAR-FW -j RETURN"
    assert [r for r in rules if " -o " in r or f" {BRIDGE} " in r] == [MODELS_DROP]
    assert re.search(rf"^MODELS_BRIDGE={re.escape(BRIDGE)}(\s|$)", SCRIPT.read_text(encoding="utf-8"), re.M)


def test_app_role_rules(fw):
    run, root = fw
    (root / ".env").write_text("TRUSTED_PROXY_IPS=172.16.0.1,172.16.0.2\nGPU_HOST_IP=10.0.0.20\nPROXY_PORT=80\n")
    rc, _, restore, out, _ = run("apply app")
    assert rc == 0, out
    for port in ("80", "8443"):
        returns = [line for line in restore.splitlines() if f"--ctorigdstport {port} -j RETURN" in line]
        assert [line.split(" -s ")[1].split()[0] for line in returns] == ["172.16.0.1", "172.16.0.2"], port
        assert f"-A HISAR-FW -i eth0 -p tcp -m conntrack --ctorigdstport {port} -j DROP" in restore
    assert BRIDGE not in restore and " -o " not in restore             # model köprüsü kuralı yalnızca gpu rolünde
    loki = [line for line in restore.splitlines() if "--ctorigdstport 3100 -j RETURN" in line]
    assert loki == ["-A HISAR-FW -i eth0 -p tcp -s 10.0.0.20 -m conntrack --ctorigdstport 3100 -j RETURN"]
    (root / ".env").write_text("GPU_HOST_IP=10.0.0.20\n")
    rc, _, restore, out, _ = run("apply app")
    assert rc == 0, out
    assert not re.search(r"--ctorigdstport (8088|8443) ", restore)
    for text in (restore, out):
        assert "8088 herkese açık" in text and "8443 herkese açık" in text


def test_failed_restore_leaves_no_partial_change(fw):
    run, root = fw
    _gpu_ready(root)
    rc, calls, _, out, _ = run("apply gpu", RESTORE_RC="2")
    assert rc != 0 and "iptables-restore başarısız; zincir değişmedi" in out, out
    assert [c for c in _mutations(calls) if not c.startswith("iptables-restore")] == []
    assert "HISAR-FW (gpu" not in out


def test_install_writes_the_unit_only_after_apply(fw):
    run, root = fw
    rc, calls, _, out, _ = run("install_unit gpu")
    assert rc != 0, out
    assert not (root / "unit").exists() and not [c for c in calls if c.startswith("systemctl")]
    _gpu_ready(root)
    rc, calls, _, out, _ = run("install_unit gpu")
    assert rc == 0, out
    assert f"ExecStart=/bin/bash {root}/host/docker-firewall.sh apply gpu" in (root / "unit").read_text()
    assert "systemctl daemon-reload" in calls and "systemctl enable hisar-docker-firewall.service" in calls


def test_remove_waits_for_the_lock(fw):
    """Kilit meşgulken temizlik sessizce yarım kalmasın (`|| true`): remove'un her iptables çağrısı `-w 5` bekler."""
    run, root = fw
    (root / "unit").write_text("")
    # kök denetimi (main'in ilk satırı) atlanır: EUID salt okunur, test kök olmadan koşar
    rc, calls, _, out, _ = run("eval \"$(declare -f main | grep -v EUID)\"\nmain remove")
    assert rc == 0 and "kaldırıldı" in out, out
    iptables = [c for c in calls if c.startswith("iptables")]
    assert [c.split()[3] for c in iptables] == ["-D", "-F", "-X"]
    assert all(c.startswith("iptables -w 5 ") for c in iptables), iptables
    assert not (root / "unit").exists()


def test_sourcing_does_not_require_root(fw):
    run, _ = fw
    rc, calls, restore, out, _ = run("true")
    assert rc == 0 and calls == [] and restore == "", out
    lines = SCRIPT.read_text(encoding="utf-8").splitlines()
    assert lines[-1] == 'if [[ ${BASH_SOURCE[0]} == "$0" ]]; then main "$@"; fi'
    main = lines.index("main() {")
    assert lines[main + 1].strip() == '[[ $EUID -eq 0 ]] || die "root gerekli (sudo)"'
    assert not [line for line in lines[:main] if "EUID" in line]
    code = [line for line in lines if not line.lstrip().startswith("#")]
    rules = [line.strip() for line in code if "rules=$(chain_rules" in line]
    ports = [line.strip() for line in code if line.strip().startswith("ports=$(python3")]
    assert len(rules) == 1 and re.search(r'\|\| die "[^"]+"$', rules[0])
    assert len(ports) == 1 and re.search(r'\|\| die "[^"]+"$', ports[0])
    assert not [line for line in code if "for port in $(" in line]
