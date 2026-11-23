"""Sürüm yükseltme planı (infra/host/affected.py): değişen dosyaya göre yalnızca etkilenen adımlar; tanınmayan yol
tam güncelleme. Her güncellemede koşan adımlar (yedek, göç, senkron, denetim) update.sh'ta koşulsuz."""
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from hisar_core.config import INFRA_DIR

_spec = importlib.util.spec_from_file_location("affected", INFRA_DIR / "host" / "affected.py")
affected = importlib.util.module_from_spec(_spec)
sys.modules["affected"] = affected            # dataclass modülünü sys.modules'ta arar
_spec.loader.exec_module(affected)
plan = affected.plan


def test_documents_and_tests_need_no_service():
    p = plan(["docs/10-portal-tasarim.md", "backend/tests/test_x.py", "frontend/e2e/a.spec.ts", "evals/x.py",
              "infra/host/update.sh", ".github/workflows/ci.yml"])
    assert not (p.full or p.app or p.portal or p.monitoring or p.observability or p.models or p.limits_sync)


def test_frontend_only_rebuilds_the_portal():
    p = plan(["frontend/src/app/navigation.ts"])
    assert p.portal and not p.app and not p.full


def test_backend_catalog_and_limits_rebuild_every_app_service():
    for path in ("backend/modules/harness/services/engine.py", "catalog/skills/x.yaml", "infra/limits.toml",
                 "infra/sandbox/browser/Dockerfile", "infra/watermark/server.py",
                 "infra/voice-agent/agent/session.py"):
        assert plan([path]).app, path


def test_compose_change_updates_app_monitoring_and_langfuse():
    p = plan(["infra/compose.yml"])
    assert p.app and p.monitoring and p.observability and not p.full


def test_model_registration_code_syncs_models():
    p = plan(["backend/modules/inference/adapters/litellm_deployments.py"])
    assert p.models and p.app and not p.full


def test_vault_configuration_refreshes_vault_and_app_without_full_update():
    p = plan(["infra/openbao/services.toml"])
    assert p.vault and p.app and not p.full
    assert not plan(["backend/modules/harness/services/engine.py"]).vault


def test_model_catalog_syncs_models_and_team_rate_change_syncs_limits():
    assert plan(["infra/litellm/config.vllm.yaml"]).models
    assert plan(["infra/models.toml"]).models and plan(["infra/models.toml"]).app
    assert plan(["infra/limits.toml"], "+team_tpm = 2000000\n-team_tpm = 200000\n").limits_sync
    assert not plan(["infra/limits.toml"], "+agent_concurrency = 10\n").limits_sync


def test_unknown_path_falls_back_to_full_update():
    p = plan(["infra/yeni-bilesen/ayar.yml"])
    assert p.full and p.unknown == ["infra/yeni-bilesen/ayar.yml"]
    assert "PLAN_FULL=1" in affected.shell(p) and "PLAN_UNKNOWN='infra/yeni-bilesen/ayar.yml'" in affected.shell(p)


# --- Kuyruk boşaltma ve bakım penceresi (ADR-096; infra/host/window.sh) -------------------------------------------
REPO = INFRA_DIR.parent
HOST = INFRA_DIR / "host"
OLD, NEW = "sha256:eski", "sha256:yeni"
# Sahte dc / make / docker: çağrı günlüğe; FAIL_ON'daki çağrı başarısız olur. `docker image inspect` ön derlemeden
# önce eski, sonra yeni kimliği döner (paylaşılan etiket derlemeyle yeni imaja geçer). `make jobs-drain` duraklatılan
# zamanlamaları stdout'a yazar; DRAIN_TIMEOUT=1 iken yazdıktan sonra süre dolmuş gibi 1 ile çıkar.
HARNESS = r"""
set -euo pipefail
adim() { echo "== $*"; }
call() { echo "$*" >> "$LOG"; [[ "$*" != "${FAIL_ON:-<yok>}" ]]; }
dc() { call "dc $*"; if [[ "$*" == "--profile app build" ]]; then touch "$INFRA/built"; fi; }
docker() {
  if [[ "$1 $2" == "image inspect" ]]; then
    if [[ -f "$INFRA/built" ]]; then echo "@NEW@"; else echo "@OLD@"; fi
    return 0
  fi
  call "docker $*"
}
make() {
  call "make $*" || return 2
  if [[ "$*" == *jobs-drain* ]]; then
    echo '{"paused_schedules": ["knowledge.sweep_objects", "task-1"]}'
    if [[ ${DRAIN_TIMEOUT:-0} == 1 ]]; then return 1; fi
  fi
  if [[ "$*" == *jobs-resume* ]]; then cat > "$INFRA/resumed"; fi
  return 0
}
has_root_token() { true; }
source "@HOST@/window.sh"
""".replace("@HOST@", str(HOST)).replace("@OLD@", OLD).replace("@NEW@", NEW)


def _window(tmp_path, body: str, **env: str) -> tuple[int, list[str], str]:
    script = tmp_path / "run.sh"
    script.write_text(HARNESS + body)
    log = tmp_path / "calls.log"
    log.touch()
    done = subprocess.run(["bash", str(script)], capture_output=True, text=True, timeout=60,
                          env={"PATH": os.environ["PATH"], "INFRA": str(tmp_path), "LOG": str(log), **env})
    return done.returncode, log.read_text().splitlines(), done.stdout + done.stderr


def _run(tmp_path, *, drain: bool, **env: str) -> tuple[int, list[str], str]:
    return _window(tmp_path, f"PLAN_DRAIN={int(drain)}; PLAN_MAINTENANCE=1; maintenance_window\n", **env)


def _state(tmp_path) -> Path:
    return tmp_path / ".drain-state.json"


@pytest.mark.parametrize("drain", [True, False])
def test_window_stops_every_app_service_before_migration_and_opens_ingress_only_with_new_code(tmp_path, drain):
    rc, calls, out = _run(tmp_path, drain=drain)
    assert rc == 0, out
    stop, up_app = calls.index("dc --profile app stop"), calls.index("make up-app")
    assert stop < calls.index("make migrate") < up_app
    assert calls.index("make bao-bootstrap") < up_app
    starts_traefik = [i for i, c in enumerate(calls) if c in ("make up-app", "dc start traefik", "make up")]
    assert starts_traefik and starts_traefik[0] > stop             # Traefik'i ilk açan çağrı durdurmadan sonra
    closed = calls.index("dc stop traefik")
    assert not {"dc start traefik", "make up"} & set(calls[closed:up_app])
    assert calls.index("make backup") > stop                       # pencere içinde yedek (yazımsız an)
    assert calls.index("dc --profile app build") < calls.index("dc stop traefik")   # ön derleme eski kod çalışırken
    # Eski imaj derlemeden önce ikinci etiketle tutulur (containerd deposunda etiketsiz imaj kaydı silinir)
    assert calls.index(f"docker tag {OLD} hisar-backend:previous") < calls.index("dc --profile app build")
    assert not _state(tmp_path).exists()                           # başarıda durum kaydı silinir
    if drain:
        assert calls.index("dc stop traefik") < calls.index("make -s jobs-drain") < stop
        assert calls.index("make -s jobs-resume") > up_app
        assert (tmp_path / "resumed").read_text().split() == ["knowledge.sweep_objects", "task-1"]
    else:
        assert not [c for c in calls if "jobs-" in c]


def test_failure_before_stop_without_drain_only_restores_the_tag_and_drops_the_state(tmp_path):
    rc, calls, out = _run(tmp_path, drain=False, FAIL_ON="make sandbox-image")
    assert rc != 0, out
    assert f"docker tag {OLD} hisar-backend:local" in calls        # ön derlemeden önce okunan kimlik
    assert not {"dc --profile app stop", "dc start traefik", "make -s jobs-resume"} & set(calls)
    assert not _state(tmp_path).exists()                           # hiçbir servis kapanmadı: sonraki güncelleme durmaz


@pytest.mark.parametrize("failing", ["make backup", "make up-app"])
def test_failure_inside_window_keeps_services_stopped_and_state(tmp_path, failing):
    rc, calls, out = _run(tmp_path, drain=True, FAIL_ON=failing)
    assert rc != 0, out
    tag = calls.index(f"docker tag {OLD} hisar-backend:local")
    assert calls.index("dc --profile app stop", tag) > tag           # etiket geri, servisler kapalı tutulur
    after = calls[calls.index(failing):]
    assert "dc start traefik" not in after and "make -s jobs-resume" not in after
    assert json.loads(_state(tmp_path).read_text())["image"] == OLD


@pytest.mark.parametrize("env", [{"FAIL_ON": "make -s jobs-drain"}, {"DRAIN_TIMEOUT": "1"}],
                         ids=["command_fails_at_start", "timeout"])
def test_drain_failure_reopens_ingress_resumes_schedules_and_restores_the_tag(tmp_path, env):
    rc, calls, out = _run(tmp_path, drain=True, **env)
    assert rc != 0, out
    assert {"dc start traefik", "make -s jobs-resume", f"docker tag {OLD} hisar-backend:local"} <= set(calls)
    assert "dc --profile app stop" not in calls and "make migrate" not in calls      # hiçbir servis değişmedi
    assert _state(tmp_path).exists()
    if "DRAIN_TIMEOUT" in env:
        assert (tmp_path / "resumed").read_text().split() == ["knowledge.sweep_objects", "task-1"]


def test_existing_state_stops_the_update_before_any_change(tmp_path):
    _state(tmp_path).write_text(json.dumps({"image": OLD, "paused_schedules": ["task-1"]}))
    rc, calls, out = _window(tmp_path, "drain_state_guard\nmake up\n")
    assert rc != 0 and calls == [] and OLD in out and "--resume-drain-state" in out
    assert _window(tmp_path, "drain_state_guard\n", RESUME_DRAIN_STATE="1")[0] == 0
    assert _window(tmp_path, "drain_state_guard\n", CLEAN="1")[0] == 0


def test_first_recorded_image_is_kept_across_builds(tmp_path):
    _state(tmp_path).write_text(json.dumps({"image": "sha256:ilk", "paused_schedules": []}))
    rc, calls, out = _run(tmp_path, drain=False, FAIL_ON="make sandbox-image")
    assert rc != 0 and "docker tag sha256:ilk hisar-backend:local" in calls, out


@pytest.mark.parametrize(("flags", "expected"), [
    ("PLAN_DRAIN=1 PLAN_MAINTENANCE=0", "1 1"), ("PLAN_DRAIN=0 PLAN_MAINTENANCE=1", "0 1"),
    ("PLAN_DRAIN=0 PLAN_MAINTENANCE=0", "0 0"), ("PLAN_DRAIN=0 PLAN_MAINTENANCE=0 FORCE_DRAIN=1", "1 1"),
    ("PLAN_DRAIN=0 PLAN_MAINTENANCE=0 FORCE_MAINTENANCE=1", "0 1"), ("PLAN_DRAIN=1 PLAN_MAINTENANCE=1 CLEAN=1", "0 0")])
def test_window_plan_flags(tmp_path, flags, expected):
    rc, _, out = _window(tmp_path, f'{flags.replace(" ", "; ")}; window_plan; echo "PLAN $PLAN_DRAIN $PLAN_MAINTENANCE"\n')
    assert rc == 0 and f"PLAN {expected}" in out


def test_markers_open_drain_and_maintenance():
    assert (plan(["infra/host/drain-required"]).drain, plan(["infra/host/drain-required"]).maintenance) == (True, True)
    p = plan(["infra/host/maintenance-required", "infra/host/update.sh"])
    assert (p.drain, p.maintenance, p.full, p.app) == (False, True, False, False)
    assert not plan(["backend/modules/harness/workflows/runs.py"]).maintenance
    assert "PLAN_DRAIN=1" in affected.shell(plan(["infra/host/drain-required"]))
    assert "PLAN_MAINTENANCE=0" in affected.shell(plan(["docs/08-dagitim.md"]))


def test_update_script_guards_first_and_wires_the_window():
    text = (HOST / "update.sh").read_text(encoding="utf-8")
    lines = text.splitlines()
    guard = next(i for i, line in enumerate(lines) if line.strip() == "drain_state_guard")
    changes = re.compile(r"^\s*(dc|make|docker|git|cp)\s")
    assert all(not changes.match(line) for line in lines[:guard])   # yarım kalan güncellemede hiçbir şey değişmez
    assert "if [[ $PLAN_MAINTENANCE == 1 ]]; then" in text and "maintenance_window" in text and "window_plan" in text
    clean = text.index('dc "${ALL[@]}" down -v --remove-orphans')
    assert text.index("drain_state delete", clean) > clean            # --clean durum kaydını siler
    for script in ("update.sh", "window.sh", "common.sh"):
        assert subprocess.run(["bash", "-n", str(HOST / script)], capture_output=True).returncode == 0, script


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()


def test_marker_files_never_change_before_the_window_code():
    """İşaret dosyasını değiştiren ilk commit, update.sh'e PLAN_MAINTENANCE dalını getiren commit'ten eski olamaz
    (sunucu PREV..HEAD'i çekip update.sh'i yeni sürümüyle baştan çalıştırır). Sığ klonda ölçülemez: hata (CI'da
    backend işinin checkout'u fetch-depth: 0)."""
    assert _git("rev-parse", "--is-shallow-repository") == "false", "sığ klon: CI checkout'ta fetch-depth: 0 gerekli"
    markers = _git("log", "--format=%H", "--reverse", "--", "infra/host/drain-required",
                   "infra/host/maintenance-required").split()
    if not markers:
        return
    window = _git("log", "--format=%H", "--reverse", "-S", "PLAN_MAINTENANCE", "--", "infra/host/update.sh").split()
    assert window, "işaret dosyası var ama update.sh'te bakım penceresi dalı yok"
    assert subprocess.run(["git", "merge-base", "--is-ancestor", window[0], markers[0]], cwd=REPO).returncode == 0
