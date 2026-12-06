"""Model durumu süzgeci (infra/gpu/model_states.py; ADR-026 eki, MY): ham `[vllm.models]` okuyan GPU betiklerinin tek
yardımcısı. `served` yalnızca açık (state yazılmazsa açık), `on_disk` açık + beklemede (emekli hariç); bilinmeyen durum
hata. Komut satırı `ports` Makefile (`GPU_PORTS`), güvenlik duvarı ve yükseltme ön kontrolü (borudan) içindir."""
import importlib.util
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from hisar_core.config import INFRA_DIR

SCRIPT = INFRA_DIR / "gpu" / "model_states.py"
_spec = importlib.util.spec_from_file_location("model_states", SCRIPT)
model_states = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(model_states)

CATALOG = """
[vllm.models.plain]
port = 8001
[vllm.models.on]
state = "active"
port = 8002
[vllm.models.spare]
state = "standby"
port = 8003
[vllm.models.old]
state = "retired"
port = 8004
"""


def _ports(*args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run([sys.executable, str(SCRIPT), "ports", *args], input=stdin, capture_output=True, text=True,
                          timeout=30)


def test_served_is_active_only_and_state_defaults_to_active():
    raw = tomllib.loads(CATALOG)
    assert list(model_states.served(raw)) == ["plain", "on"]


def test_on_disk_keeps_standby_and_drops_retired():
    raw = tomllib.loads(CATALOG)
    assert list(model_states.on_disk(raw)) == ["plain", "on", "spare"]


def test_unknown_state_is_an_error_not_a_guess():
    raw = tomllib.loads(CATALOG + '[vllm.models.odd]\nstate = "maintenance"\nport = 8005\n')
    for select in (model_states.served, model_states.on_disk):
        with pytest.raises(ValueError, match="odd: bilinmeyen state 'maintenance'"):
            select(raw)


@pytest.mark.parametrize(("selector", "expected"), [("served", "8001 8002"), ("on_disk", "8001 8002 8003")])
def test_ports_command_reads_a_file(tmp_path, selector, expected):
    path = tmp_path / "models.toml"
    path.write_text(CATALOG, encoding="utf-8")
    done = _ports(selector, str(path))
    assert (done.returncode, done.stdout.strip()) == (0, expected), done.stderr


@pytest.mark.parametrize(("selector", "expected"), [("served", "8001 8002"), ("on_disk", "8001 8002 8003")])
def test_ports_command_reads_stdin(selector, expected):
    done = _ports(selector, "-", stdin=CATALOG)
    assert (done.returncode, done.stdout.strip()) == (0, expected), done.stderr


def test_ports_command_defaults_to_the_repository_catalog():
    """Dosya yazılmazsa infra/models.toml: bugünkü katalogda her vLLM modeli açık (state yok) → bütün portlar."""
    models = tomllib.loads((INFRA_DIR / "models.toml").read_text(encoding="utf-8"))["vllm"]["models"]
    done = _ports("served")
    assert done.returncode == 0, done.stderr
    assert done.stdout.split() == [str(m["port"]) for m in models.values() if m.get("state", "active") == "active"]


@pytest.mark.parametrize("stdin", ["[vllm.models.\nport = \n", "", '[vllm.models.x]\nstate = "paused"\nport = 1\n'])
def test_unreadable_catalog_fails_without_ports(stdin):
    """Bozuk dosya, boş girdi ya da bilinmeyen durum: çıkış 1, stdout boş (güvenlik duvarı `|| die` ile durur)."""
    done = _ports("served", "-", stdin=stdin)
    assert (done.returncode, done.stdout) == (1, "") and "okunamadı" in done.stderr


@pytest.mark.parametrize("args", [[], ["all"], ["served", "a", "b"]])
def test_bad_usage_exits_2(args):
    done = _ports(*args)
    assert done.returncode == 2 and "kullanım" in done.stderr


def _target(makefile: str, name: str) -> str:
    return makefile.split(f"\n{name}:", 1)[1].split("\n\n", 1)[0]


def test_make_uses_the_filter_and_gpu_up_removes_stopped_models():
    """Tünel portları yalnızca açık modeller; `gpu-up` (tam set) dosyadan çıkan, yani kapatılan modelin servisini
    kaldırır. `gpu-models-up` yalnızca model dosyasıyla çalışır: orada --remove-orphans izleme servislerini de silerdi."""
    makefile = (INFRA_DIR / "Makefile").read_text(encoding="utf-8")
    assert "GPU_PORTS = $(shell python3 gpu/model_states.py ports served)" in makefile
    assert "$(GPU_COMPOSE) up -d --remove-orphans" in _target(makefile, "gpu-up")
    assert "--remove-orphans" not in _target(makefile, "gpu-models-up")


def test_every_raw_model_reader_in_infra_goes_through_the_filter():
    """Ham `[vllm.models]` tablosunu yalnızca süzgeç okur (ikinci kopya yok, §6 madde 0); indirme diskteki (açık +
    beklemede), duman testi çalışan (açık) modelleri alır. Betiklerin sınanabilir bir birimi yok: kullanım yeri metinden."""
    tracked = subprocess.run(["git", "-C", str(INFRA_DIR), "ls-files", "--cached", "--others", "--exclude-standard", "--",
                              "*.py", "*.sh", "Makefile"],
                             capture_output=True, text=True, check=True).stdout.split()   # .gitignore dışı (.env değil)
    raw = re.compile(r"""\[["']models["']\]""")
    assert [path for path in tracked
            if raw.search((INFRA_DIR / path).read_text(encoding="utf-8"))] == ["gpu/model_states.py"]
    assert "for key, m in on_disk(raw).items():" in (INFRA_DIR / "gpu" / "fetch-models.sh").read_text(encoding="utf-8")
    assert "MODELS = served(RAW)" in (INFRA_DIR / "gpu" / "smoke.py").read_text(encoding="utf-8")
    preflight = (INFRA_DIR / "host" / "preflight.sh").read_text(encoding="utf-8")
    loop = next(line for line in preflight.splitlines() if line.startswith("for port in"))
    assert loop.endswith("| python3 gpu/model_states.py ports served -); do")   # yeni sürümün açık modelleri


SCRIPT_CATALOG = 'prefix = "hisar"\n' + "".join(
    f'[vllm.models.{key}]\n{state}port = {port}\nkind = "chat"\nhf = "org/{key}"\ndir = "{key}"\n'
    for key, state, port in (("on", "", 8001), ("spare", 'state = "standby"\n', 8002),
                             ("old", 'state = "retired"\n', 8003))) + "[vllm.roles]\n"


def _run_gpu_script(tmp_path, script: str, *keys: str) -> subprocess.CompletedProcess[str]:
    """Betik kopyası infra düzeninde (gpu/ + models.toml) sahte katalogla; ağ ve indirme aracına varmadan biter."""
    (tmp_path / "gpu").mkdir()
    for name in (script, "model_states.py"):
        (tmp_path / "gpu" / name).write_text((INFRA_DIR / "gpu" / name).read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "models.toml").write_text(SCRIPT_CATALOG, encoding="utf-8")
    command = ["bash"] if script.endswith(".sh") else [sys.executable]
    env = {"PATH": f"{Path(sys.executable).parent}:/usr/bin:/bin", "HOME": str(tmp_path / "home"),
           "SMOKE_HOST": "127.0.0.1"}                                    # python3 = test yorumlayıcısı (tomllib)
    return subprocess.run([*command, str(tmp_path / "gpu" / script), *keys], capture_output=True, text=True,
                          timeout=60, env=env, cwd=tmp_path)


@pytest.mark.parametrize(("keys", "reason"), [(["spare"], "spare: açık değil (state=standby)"),
                                              (["old"], "old: açık değil (state=retired)"),
                                              (["on", "yok"], "yok: katalogda yok")])
def test_smoke_rejects_a_selected_model_that_is_not_running(tmp_path, keys, reason):
    """`make gpu-smoke m=<anahtar>`: açık olmayan ya da yazımı yanlış anahtar "0 hatalı" ile geçmez (§4.2.6); hiçbir
    modele istek atılmadan çıkış 1, nedeni adıyla."""
    done = _run_gpu_script(tmp_path, "smoke.py", *keys)
    assert done.returncode == 1 and f"HATA: {reason}" in done.stderr, done.stderr
    assert "Hedef" not in done.stdout


@pytest.mark.parametrize("keys", [["old"], ["on", "yok"]])
def test_fetch_rejects_a_selected_model_that_is_not_on_disk(tmp_path, keys):
    """`make gpu-fetch m=<anahtar>`: emekli ya da katalogda olmayan anahtar sessizce atlanıp "Bitti" demez; indirme
    aracı kurulmadan çıkış 1."""
    done = _run_gpu_script(tmp_path, "fetch-models.sh", *keys)
    assert done.returncode == 1 and f"HATA: {keys[-1]} indirilecekler arasında yok" in done.stdout, done.stdout
    assert "huggingface_hub kuruluyor" not in done.stdout and not (tmp_path / "home").exists()
