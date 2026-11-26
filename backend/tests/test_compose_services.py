"""GH adım 1: uygulama servisleri adlarıyla durur (infra/host/compose_services.py). Compose servis adı verilmeden
`stop` etkin bütün servisleri (profilsiz çekirdek dahil) durdurur; ad listesi Compose modelindeki `profiles`'tan."""
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys

import pytest
import yaml

from hisar_core.config import INFRA_DIR

_spec = importlib.util.spec_from_file_location("compose_services", INFRA_DIR / "host" / "compose_services.py")
compose_services = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(compose_services)

MODEL = yaml.safe_load((INFRA_DIR / "compose.yml").read_text(encoding="utf-8"))
APP_SERVICES = sorted(n for n, s in MODEL["services"].items() if "app" in (s.get("profiles") or []))
CONFIG_ARGS = ("--profile", "app", "config", "--format", "json")  # window.sh, Makefile down-app ile aynı
CORE = {"postgres", "redis", "openbao", "keycloak", "litellm", "objectstore", "mcp-egress"}
# GH öncesi elle listelenen down-app'te eksik kalanlar (veritabanına yazan işçiler dahil)
FORMERLY_MISSED = {"ops-api", "runs-worker", "webhook-worker", "voice-worker", "api-bridge", "litellm-admin",
                   "voice-agent", "watermark", "secrets-voice-agent", "secrets-watermark"}


def _run_main(model_text: str, monkeypatch, capsys) -> tuple[int, str, str]:
    monkeypatch.setattr(sys, "stdin", io.StringIO(model_text))
    rc = compose_services.main(["compose_services.py", "app"])
    captured = capsys.readouterr()
    return rc, captured.out, captured.err


def _main(model_text: str, monkeypatch, capsys) -> tuple[int, str]:
    rc, out, _ = _run_main(model_text, monkeypatch, capsys)
    return rc, out


def test_app_profile_lists_every_app_service_and_no_core_service():
    names = compose_services.profile_services(MODEL, "app")
    assert names == APP_SERVICES
    assert not CORE & set(names)
    assert set(names) >= FORMERLY_MISSED


@pytest.mark.parametrize("model_text", [
    json.dumps({"services": {"postgres": {}, "mon": {"profiles": ["monitoring"]}}}), json.dumps({"services": {}}),
    "", "[]"], ids=["no_app_service", "no_service", "empty_input", "not_an_object"])
def test_empty_profile_fails_instead_of_stopping_everything(model_text, monkeypatch, capsys):
    rc, out = _main(model_text, monkeypatch, capsys)
    assert rc == 1 and out == ""


@pytest.mark.parametrize("files", [("compose.yml",), ("compose.yml", "compose.gvisor.yml")], ids=["core", "gvisor"])
def test_compose_model_matches_yaml(files, monkeypatch, capsys):
    """K5: Compose'un çözümlediği model (çapa, birleştirme, katman) YAML okumasıyla aynı listeyi verir. Komut pencere ve
    down-app ile aynı (CONFIG_ARGS); `--no-interpolate` Compose < 2.40.3'te `${VAR:-x}:hedef` satırında düşer (GH s4)."""
    docker = shutil.which("docker")
    if docker is None or subprocess.run([docker, "compose", "version"], capture_output=True).returncode != 0:
        pytest.skip("docker compose yok")
    file_args = [arg for f in files for arg in ("-f", f)]
    done = subprocess.run([docker, "compose", "--env-file", ".env.example", *file_args, *CONFIG_ARGS],
                          cwd=INFRA_DIR, capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr
    rc, out = _main(done.stdout, monkeypatch, capsys)
    assert rc == 0 and out.split() == APP_SERVICES


def test_model_content_never_reaches_output(monkeypatch, capsys):
    """Interpolasyonlu model `.env` değerlerini taşır: süzgeç yalnızca ad basar, bozuk girdide içerik basmaz."""
    sentinel = "SAHTE-GIZLI"
    model = json.dumps({"services": {"portal-api": {"profiles": ["app"], "environment": {"S": sentinel}},
                                     "postgres": {"environment": {"P": sentinel}}}})
    cut = model[: model.index(sentinel) + len(sentinel) + 1]   # tam değeri taşır, JSON yine geçersiz
    assert sentinel in cut
    rc, out, err = _run_main(cut, monkeypatch, capsys)
    assert rc == 1 and out == "" and err and sentinel not in err
    rc, out, err = _run_main(model, monkeypatch, capsys)
    assert rc == 0 and out.split() == ["portal-api"] and sentinel not in out + err


def _body(text: str, name: str) -> str:
    """Kabuk işlevinin gövdesi: `name() {` satırından ilk sütun-başı `}`'a kadar."""
    start = text.index(f"{name}() {{")
    return text[start:text.index("\n}", start)]


def test_down_app_uses_the_compose_profile():
    """Makefile down-app ve window.sh stop_app_services aynı süzgeç; errexit'e dayanmayan açık denetim (GH şart 1)."""
    makefile = (INFRA_DIR / "Makefile").read_text(encoding="utf-8")
    recipe = re.search(r"^down-app:.*\n\t(.*)$", makefile, re.M).group(1)
    for part in ("host/compose_services.py app", "set -euo pipefail", "|| exit 1", "test -n"):
        assert part in recipe, part
    assert not {"traefik", "portal-api", "ops-api"} & set(re.findall(r"[\w-]+", recipe))
    window = (INFRA_DIR / "host" / "window.sh").read_text(encoding="utf-8")
    body = _body(window, "stop_app_services")
    assert " ".join(CONFIG_ARGS) in recipe and " ".join(CONFIG_ARGS) in body
    for text in (recipe, window, (INFRA_DIR / "host" / "compose_services.py").read_text(encoding="utf-8")):
        assert "--no-interpolate" not in text
    assert "compose_services.py\" app) \\\n    || return 1" in body and "[[ -n $out ]] || return 1" in body
    assert 'dc stop "${names[@]}"' in body
    assert "--profile app stop" not in window
