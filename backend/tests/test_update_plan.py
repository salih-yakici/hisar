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
from tests.test_compose_services import APP_SERVICES, CONFIG_ARGS, CORE
from tests.test_compose_services import MODEL as COMPOSE_MODEL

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
                 "infra/voice-agent/agent/session.py", "infra/asterisk/config/pjsip.conf",
                 "infra/asterisk/Dockerfile"):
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


def test_presentation_engine_rollout_refreshes_vault_and_app_without_window():
    """SM (ADR-108): yeni süreç, nesne deposu kullanıcısı, kasa yolları ve alarmlar uygulama + kasa + izleme planına
    girer, tam güncelleme olmaz; docgen-service uygulama profilinde (pencere onu da adla durdurur). Ekleme göçü eski
    kodla çalışır: bakım penceresi ve boşaltma işareti değişmez (ADR-096)."""
    p = plan(["backend/apps/docgen_service/main.py", "backend/modules/docgen/adapters/s3_objects.py",
              "infra/compose.yml", "infra/objectstore/docgen-policy.json", "infra/openbao/services.toml",
              "infra/openbao/db-roles.toml", "infra/observability/prometheus/targets/app.yml",
              "infra/observability/loki/rules/fake/logs.yml", "infra/.env.example", "infra/env_secrets.py"])
    assert p.app and p.vault and p.monitoring and not p.full and not (p.drain or p.maintenance)
    assert "docgen-service" in APP_SERVICES


def test_model_catalog_syncs_models_and_team_rate_change_syncs_limits():
    assert plan(["infra/litellm/config.vllm.yaml"]).models
    assert plan(["infra/models.toml"]).models and plan(["infra/models.toml"]).app
    assert plan(["infra/limits.toml"], "+team_tpm = 2000000\n-team_tpm = 200000\n").limits_sync
    assert not plan(["infra/limits.toml"], "+agent_concurrency = 10\n").limits_sync


def test_model_state_filter_syncs_models_but_other_gpu_files_stay_ignored():
    """Durum süzgeci uygulama sunucusunda izleme hedeflerini belirler (gpu_targets.py): değişince models (→ models-sync
    + gpu-targets); infra/gpu/ altındaki diğer dosyalar yok sayılmaya devam eder (ADR-026 eki, MY)."""
    p = plan(["infra/gpu/model_states.py"])
    assert p.models and not (p.full or p.app or p.monitoring) and p.unknown == []
    for path in ("infra/gpu/fetch-models.sh", "infra/gpu/smoke.py", "infra/gpu/model_states.pyc"):
        q = plan([path])
        assert not (q.full or q.app or q.models or q.monitoring), path


def test_update_script_regenerates_gpu_targets_whenever_models_sync():
    """Kabul 7 (MY): model kataloğu değişince izleme hedefleri yeniden üretilir — models-sync ile aynı koşulda."""
    lines = (HOST / "update.sh").read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip() == 'if should_run "$PLAN_MODELS"; then')
    end = next(i for i in range(start, len(lines)) if lines[i].strip() == "else")
    assert [line.strip() for line in lines[start + 1:end]] == ["make models-sync", "make gpu-targets"]
    assert sum("make gpu-targets" in line for line in lines if not line.lstrip().startswith("#")) == 1


def test_unknown_path_falls_back_to_full_update():
    p = plan(["infra/yeni-bilesen/ayar.yml"])
    assert p.full and p.unknown == ["infra/yeni-bilesen/ayar.yml"]
    assert "PLAN_FULL=1" in affected.shell(p) and "PLAN_UNKNOWN='infra/yeni-bilesen/ayar.yml'" in affected.shell(p)


# --- Kuyruk boşaltma ve bakım penceresi (ADR-096; infra/host/window.sh) -------------------------------------------
REPO = INFRA_DIR.parent
HOST = INFRA_DIR / "host"
OLD, NEW = "sha256:eski", "sha256:yeni"
# GH: pencere uygulama servislerini adlarıyla durdurur; adlar Compose modelindeki `profiles`'tan (compose_services.py)
STOP_APP = "dc stop " + " ".join(APP_SERVICES)
# Sahte dc / make / docker: çağrı günlüğe; FAIL_ON'daki çağrı başarısız olur. `docker image inspect` ön derlemeden
# önce eski, sonra yeni kimliği döner (paylaşılan etiket derlemeyle yeni imaja geçer). `make jobs-drain` duraklatılan
# zamanlamaları stdout'a yazar; DRAIN_TIMEOUT=1 iken yazdıktan sonra süre dolmuş gibi 1 ile çıkar. `dc … config`
# COMPOSE_JSON'daki modeli basar; CONFIG=fail 1 döner, CONFIG=empty servissiz model, CONFIG=silent hiçbir şey basmaz.
HARNESS = r"""
set -euo pipefail
adim() { echo "== $*"; }
call() { echo "$*" >> "$LOG"; [[ "$*" != "${FAIL_ON:-<yok>}" ]]; }
dc() {
  call "dc $*"
  if [[ "$*" == "--profile app build" ]]; then touch "$INFRA/built"; fi
  if [[ "$*" == "@CONFIG@" ]]; then
    case ${CONFIG:-model} in
      fail) return 1 ;;
      empty) echo '{"services": {}}' ;;
      silent) ;;
      *) cat "$COMPOSE_JSON" ;;
    esac
  fi
}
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
source "@HOST@/window.sh"
source "@HOST@/vault.sh"
has_root_token() { [[ ${ROOT:-1} == 1 ]]; }      # vault.sh'den sonra: gerçek işlevi ROOT ile değiştirir
""".replace("@HOST@", str(HOST)).replace("@OLD@", OLD).replace("@NEW@", NEW).replace("@CONFIG@", " ".join(CONFIG_ARGS))


def _window(tmp_path, body: str, *, infra: Path | None = None, **env: str) -> tuple[int, list[str], str]:
    """`infra` verilirse koşum orada (gerçek git kurgusunda klonun infra/ dizini), yoksa tmp_path'te."""
    infra = infra or tmp_path
    script = tmp_path / "run.sh"
    script.write_text(HARNESS + body)
    log = tmp_path / "calls.log"
    log.touch()
    model = tmp_path / "compose.json"
    model.write_text(json.dumps(COMPOSE_MODEL))
    done = subprocess.run(["bash", str(script)], capture_output=True, text=True, timeout=60, cwd=infra,
                          env={"PATH": os.environ["PATH"], "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1",
                               "INFRA": str(infra), "LOG": str(log), "COMPOSE_JSON": str(model), **env})
    return done.returncode, log.read_text().splitlines(), done.stdout + done.stderr


def _run(tmp_path, *, drain: bool, vault: bool = False, **env: str) -> tuple[int, list[str], str]:
    body = f"PLAN_DRAIN={int(drain)}; PLAN_MAINTENANCE=1; PLAN_VAULT={int(vault)}; maintenance_window\n"
    return _window(tmp_path, body, **env)


def _state(tmp_path) -> Path:
    return tmp_path / ".drain-state.json"


@pytest.mark.parametrize("drain", [True, False])
def test_window_stops_every_app_service_before_migration_and_opens_ingress_only_with_new_code(tmp_path, drain):
    rc, calls, out = _run(tmp_path, drain=drain)
    assert rc == 0, out
    stop, up_app = calls.index(STOP_APP), calls.index("make up-app")
    assert stop < calls.index("make migrate") < up_app
    assert calls.index("make bao-bootstrap") < up_app
    starts_traefik = [i for i, c in enumerate(calls) if c in ("make up-app", "dc start traefik", "make up")]
    # DIS: kurum realm'leri yeni kodla, göç ve kasadan sonra, giriş açılmadan eşitlenir
    assert calls.index("make bao-bootstrap") < calls.index("make kc-sync-realms") < up_app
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
    assert not {STOP_APP, "dc start traefik", "make -s jobs-resume"} & set(calls)
    assert not _state(tmp_path).exists()                           # hiçbir servis kapanmadı: sonraki güncelleme durmaz


@pytest.mark.parametrize("failing", ["make backup", "make kc-sync-realms", "make up-app"])
def test_failure_inside_window_keeps_services_stopped_and_state(tmp_path, failing):
    rc, calls, out = _run(tmp_path, drain=True, FAIL_ON=failing)
    assert rc != 0, out
    tag = calls.index(f"docker tag {OLD} hisar-backend:local")
    assert calls.index(STOP_APP, tag) > tag           # etiket geri, servisler kapalı tutulur
    after = calls[calls.index(failing):]
    assert "dc start traefik" not in after and "make -s jobs-resume" not in after
    assert json.loads(_state(tmp_path).read_text())["image"] == OLD


@pytest.mark.parametrize("env", [{"FAIL_ON": "make -s jobs-drain"}, {"DRAIN_TIMEOUT": "1"}],
                         ids=["command_fails_at_start", "timeout"])
def test_drain_failure_reopens_ingress_resumes_schedules_and_restores_the_tag(tmp_path, env):
    rc, calls, out = _run(tmp_path, drain=True, **env)
    assert rc != 0, out
    assert {"dc start traefik", "make -s jobs-resume", f"docker tag {OLD} hisar-backend:local"} <= set(calls)
    assert STOP_APP not in calls and "make migrate" not in calls      # hiçbir servis değişmedi
    assert _state(tmp_path).exists()
    if "DRAIN_TIMEOUT" in env:
        assert (tmp_path / "resumed").read_text().split() == ["knowledge.sweep_objects", "task-1"]


@pytest.mark.parametrize("drain", [True, False])
def test_missing_guard_tokens_stop_the_update_while_old_services_still_run(tmp_path, drain):
    """KAY (ADR-112): guard-service belirteçsiz açılmaz ve model çağrıları korumasız geçer; denetim yeni imajla, hiçbir
    servis durmadan koşar."""
    rc, calls, out = _run(tmp_path, drain=drain)
    assert rc == 0, out
    assert calls.index("dc --profile app build") < calls.index("make guard-check") < calls.index("dc stop traefik")
    failed = tmp_path / "failed"
    failed.mkdir()
    rc, calls, out = _run(failed, drain=drain, FAIL_ON="make guard-check")
    assert rc != 0 and f"docker tag {OLD} hisar-backend:local" in calls, out
    assert not {STOP_APP, "dc stop traefik", "make migrate"} & set(calls)


def test_window_leaves_the_guard_check_to_up_app_when_the_vault_changed(tmp_path):
    """Eksik belirteci pencere içindeki bao-import üretir: önceden denetim güncellemeyi boşuna durdururdu."""
    rc, calls, out = _run(tmp_path, drain=False, vault=True)
    assert rc == 0 and "make guard-check" not in calls, out
    assert calls.index("make bao-import") < calls.index("make up-app")


@pytest.mark.parametrize(("env", "problem"), [
    ({}, None), ({"RUN_DETAIL_ENABLED": "true"}, "GUARD_TOKEN_AGENT tanımlı değil; GUARD_TOKEN_RUNS tanımlı değil"),
    ({"RUN_DETAIL_ENABLED": "true", "GUARD_TOKEN_AGENT": "belirtec-a", "GUARD_TOKEN_RUNS": "belirtec-a"}, "aynı"),
    ({"RUN_DETAIL_ENABLED": "true", "GUARD_TOKEN_AGENT": "belirtec-a", "GUARD_TOKEN_RUNS": "belirtec-b"}, None)])
def test_guard_check_runs_the_services_own_start_up_check(env, problem):
    """`make guard-check` betiği stdin'den, konteynerdeki gibi; değer basılmaz."""
    base = {"PATH": os.environ["PATH"], "PYTHONPATH": str(REPO / "backend"), "GUARD_GATEWAY_SECRET": "belirtec-g",
            "GUARD_TOKEN_PORTAL": "belirtec-p", "GUARD_TOKEN_OPS": "belirtec-o"}
    done = subprocess.run([sys.executable, "-"], input=(HOST / "guard_check.py").read_text(encoding="utf-8"),
                          capture_output=True, text=True, timeout=60, cwd=REPO / "backend", env={**base, **env})
    out = done.stdout + done.stderr
    assert done.returncode == (1 if problem else 0) and (problem or "belirteçleri tam") in out, out
    assert "belirtec-" not in out


@pytest.mark.parametrize("target", ["up-app", "up-app-nobuild", "up-all"])
def test_app_targets_check_guard_tokens_before_any_service_changes(target):
    def plan_of(value: str) -> list[str]:
        done = subprocess.run(["make", "-n", target, f"RUN_DETAIL_ENABLED={value}"], capture_output=True, text=True,
                              timeout=60, cwd=INFRA_DIR)
        assert done.returncode == 0, done.stderr
        return done.stdout.splitlines()
    lines = plan_of("true")
    check = next(i for i, line in enumerate(lines) if "host/guard_check.py" in line)
    up = next(i for i, line in enumerate(lines) if "--profile app" in line and " up -d" in line)
    vault = next(i for i, line in enumerate(lines) if line.endswith("up -d --wait openbao"))    # make down sonrası da
    assert vault < check < up
    if target != "up-app-nobuild":
        assert next(i for i, line in enumerate(lines) if line.endswith("build portal-api")) < check   # yeni imaj
    assert not any("guard_check" in line or line.endswith("build portal-api") for line in plan_of("false"))


def _bare_stops(calls: list[str]) -> list[str]:
    """Adsız `dc stop` (etkin her servisi, çekirdek dahil, durdurur)."""
    return [c for c in calls if c.split()[:2] == ["dc", "stop"] and len(c.split()) == 2]


def test_window_stops_only_app_services(tmp_path):
    rc, calls, out = _run(tmp_path, drain=False)
    assert rc == 0, out
    stops = [c for c in calls if c.startswith("dc stop ") and c != "dc stop traefik"]
    assert stops == [STOP_APP] and not [c for c in calls if "--profile app stop" in c]
    assert not CORE & set(STOP_APP.split()[2:])
    stop = calls.index(STOP_APP)
    assert stop < calls.index("make backup") < calls.index("make migrate") < calls.index("make up-app")


@pytest.mark.parametrize("failing", ["make backup", "make up-app"])
def test_restore_stops_only_app_services(tmp_path, failing):
    rc, calls, out = _run(tmp_path, drain=False, FAIL_ON=failing)
    assert rc != 0, out
    tag = calls.index(f"docker tag {OLD} hisar-backend:local")
    assert calls[tag:].count(STOP_APP) == 1 and not _bare_stops(calls)


@pytest.mark.parametrize("config", ["fail", "empty", "silent"])
def test_failed_filter_never_stops_without_names(tmp_path, config):
    """GH şart 1: süzgeç ya da `dc config` başarısızsa `dc stop` hiç koşmaz (adsız satır çekirdeği durdurur)."""
    rc, calls, out = _window(tmp_path, "maintenance_restore\n", CONFIG=config)
    assert rc != 0 and "UYARI: uygulama servisleri durdurulamadı" in out, out
    assert "make down-app" not in out and "compose.yml ps" in out and "stop <ad>" in out
    assert not [c for c in calls if c.startswith("dc stop")]
    rc, calls, out = _run(tmp_path, drain=False, CONFIG=config)
    assert rc != 0 and "UYARI: uygulama servisleri durdurulamadı" in out, out
    assert not _bare_stops(calls) and "make backup" not in calls and "make down-app" not in out
    assert [c for c in calls if c.startswith("dc stop")] == ["dc stop traefik"]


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
    for script in ("update.sh", "window.sh", "common.sh", "vault.sh"):
        assert subprocess.run(["bash", "-n", str(HOST / script)], capture_output=True).returncode == 0, script


def _bare_call(lines: list[str], start: str) -> int:
    """`start` ile başlayan tek satırın sırası; satır yalın komut olmalı (if / || / && / ! bağlamında bash errexit'i
    kapatır, plan çıktısının çıkış kodu güvencesi düşer)."""
    hits = [i for i, line in enumerate(lines) if start in line and not line.lstrip().startswith("#")]
    assert len(hits) == 1, (start, hits)
    line, previous = lines[hits[0]].strip(), lines[hits[0] - 1].rstrip()
    assert line.startswith(start), line
    code = line.split("  #")[0]
    assert not re.search(r"&&|\|\||^!|^if\b|^while\b|^until\b", code), line
    assert not previous.endswith(("\\", "&&", "||", "|")), previous
    return hits[0]


def test_update_script_checks_the_vault_before_pulling_and_sets_up_the_vault_before_up_app():
    """KD: kasa değiştiyse ve kök yoksa kod çekilmeden durulur; çekilen aralık denetlenenle aynı; plan çıktısı önce
    değişkene (eval "$(…)" çıkış kodunu yaymaz); kasa kurulumu pencere dışında da make up-app'ten önce."""
    text = (HOST / "update.sh").read_text(encoding="utf-8")
    lines = text.splitlines()
    guard = _bare_call(lines, 'incoming_vault_guard "')
    merge = next(i for i, line in enumerate(lines) if line.strip().startswith('git -C .. merge --ff-only "$UPSTREAM"'))
    stash = next(i for i, line in enumerate(lines) if "git -C .. stash push" in line)
    prev = next(i for i, line in enumerate(lines) if line.strip().startswith("PREV=$(git"))
    drain_guard = next(i for i, line in enumerate(lines) if line.strip() == "drain_state_guard")
    assert drain_guard < guard < prev < merge and guard < stash < merge
    assert "git -C .. pull" not in text
    assert 'exec env GUNCELLE_PREV="$PREV"' in text
    _bare_call(lines, 'plan=$(python3 host/affected.py "$PREV" HEAD)')
    assert lines[_bare_call(lines, 'plan=$(python3') + 1].strip() == 'eval "$plan"'
    vault_text = (HOST / "vault.sh").read_text(encoding="utf-8")
    vault_lines = vault_text.splitlines()
    for start in ("UPSTREAM=$(git -C .. rev-parse", "incoming=$(git -C .. show"):
        _bare_call(vault_lines, start)
    for name, body in (("update.sh", lines), ("vault.sh", vault_lines)):
        code = [line.split("  #")[0] for line in body if not line.lstrip().startswith("#")]
        assert not [line for line in code if re.search(r'eval\s+"\$\(', line)], name
    assert "has_root_token()" not in text                            # tek tanım vault.sh'de
    # Pencere dışı dal: göç → vault_setup → (plana göre) make up-app
    outside = lines.index("else", next(i for i, line in enumerate(lines) if line.strip() == "maintenance_window"))
    setup = next(i for i, line in enumerate(lines) if line.strip().startswith("vault_setup"))
    assert outside < next(i for i in range(outside, len(lines)) if lines[i].strip() == "make migrate") < setup
    assert setup < next(i for i, line in enumerate(lines) if line.strip().startswith("make up-app"))
    # GH adım 2: .env denetimi Plan'dan önce yalın env_check; kimlik dosyaları kasa kurulumundan sonra (vault.sh)
    assert _bare_call(lines, "env_check") < lines.index('adim "Plan"')
    assert "env_secrets.py check" not in text
    usage = (INFRA_DIR / "env_secrets.py").read_text(encoding="utf-8").split('"""')[1].splitlines()
    assert "X" not in usage
    for command in ("check", "check-core"):
        assert any(line.startswith(f"  python3 env_secrets.py {command} ") for line in usage), command


def _keycloak_block(tmp_path, *, clean: int, maintenance: int, **env: str) -> tuple[int, list[str], str]:
    """update.sh'ın kendi satırları: Keycloak beklemesinden kurum realm eşitlemesinin sonuna; dış komutlar sahte."""
    text = (HOST / "update.sh").read_text(encoding="utf-8")
    block = text[text.index("\nbekle_keycloak\n"):text.index("\nmake litellm-settings")]
    body = ('bekle_keycloak() { call bekle_keycloak; }\nmaintenance_window() { call maintenance_window; }\n'
            'should_run() { [[ $1 == 1 ]]; }\n'
            f"CLEAN={clean}; PLAN_MAINTENANCE={maintenance}; PLAN_VAULT=0; PLAN_APP=1; PLAN_PORTAL=0\n"
            f"PLAN_MONITORING=0; PLAN_LANGFUSE=0; FIRST_BACKUP=''\n{block}\n")
    return _window(tmp_path, body, **env)


def test_keycloak_upgrade_order(tmp_path):
    """DIS: kapsam Keycloak açılınca atanır, eşitleme ondan sonra; pencerede eşitleme pencerenin içinde, bir kez.
    Temiz kurulumda kasanın imza anahtarı ancak vault_setup'tan sonra vardır."""
    def run(name: str, **kw: int) -> list[str]:
        (tmp_path / name).mkdir()
        rc, calls, out = _keycloak_block(tmp_path / name, **kw)
        assert rc == 0, out
        return calls

    window = run("window", clean=0, maintenance=1)
    assert window[:3] == ["bekle_keycloak", "make kc-provisioner", "maintenance_window"]
    assert "make kc-sync-realms" not in window                       # pencerenin içinde koştu
    plain = run("plain", clean=0, maintenance=0)
    assert plain[:2] == ["bekle_keycloak", "make kc-provisioner"]
    assert plain.index("make up-app") < plain.index("make kc-sync-realms")
    clean = run("clean", clean=1, maintenance=0)
    assert clean.index("make bao-bootstrap") < clean.index("make kc-provisioner") < clean.index("make up-app")
    assert all(calls.count("make kc-provisioner") == 1 for calls in (window, plain, clean))


@pytest.mark.parametrize(("failing", "never"), [("make kc-provisioner", "make migrate"),
                                                ("make kc-sync-realms", "make litellm-settings")])
def test_keycloak_step_failure_stops_the_update(tmp_path, failing, never):
    rc, calls, out = _keycloak_block(tmp_path, clean=0, maintenance=0, FAIL_ON=failing)
    assert rc != 0 and calls[-1] == failing and never not in calls, out


def _update_part(start: str, end: str) -> str:
    text = (HOST / "update.sh").read_text(encoding="utf-8")
    return text[text.index(start):text.index(end)]


RESUME_HEAD = _update_part("\nFIRST_BACKUP=", "\nadim \".env: yeni")


def _stopped(tmp_path, failing: str, **env: str) -> tuple[list[str], str]:
    """update.sh'ın Keycloak'tan kurum realm eşitlemesine kadarki satırları pencereyle; dönen: sürdürme komutları."""
    body = ("PREV=abc1234; STAMP=20270102-1015; set -- --drain\nbekle_keycloak() { :; }\nshould_run() { return 1; }\n"
            "CLEAN=0; PLAN_MAINTENANCE=1; PLAN_VAULT=0; PLAN_DRAIN=${DRAIN:-0}; PLAN_MONITORING=0; PLAN_LANGFUSE=0\n"
            + RESUME_HEAD + _update_part("\nbekle_keycloak\n", "\nmake litellm-settings"))
    tmp_path.mkdir()
    rc, calls, out = _window(tmp_path, body, FAIL_ON=failing, GUNCELLE_YEDEK="/b/ilk (Keycloak: kc:1)", **env)
    assert (rc != 0) == (failing != ""), out
    assert failing in calls or not failing, out
    return [line.strip() for line in out.splitlines() if "host/update.sh" in line], out


def test_stopped_update_prints_the_command_that_keeps_the_plan(tmp_path):
    """DIS: yalın ikinci koşuda PREV = HEAD olur, pencere açılmaz ve uygulama eski imajla kalır; komut PREV'i taşır.
    Pencere kapandıktan sonra aynı plan pencereyi yeniden açar ve eski imaj etiketini ezerdi: yalnızca --full."""
    backup = "GUNCELLE_YEDEK='/b/ilk (Keycloak: kc:1)' "
    command = backup + "GUNCELLE_PREV=abc1234 GUNCELLE_STAMP=20270102-1015 bash ~/hisar/infra/host/update.sh --drain"
    resume = command + " --resume-drain-state"
    assert _stopped(tmp_path / "a", "make kc-provisioner")[0] == [command]
    assert _stopped(tmp_path / "b", "make sandbox-image")[0] == [command]
    assert _stopped(tmp_path / "c", "make sandbox-image", DRAIN="1")[0] == [resume]
    assert _stopped(tmp_path / "d", "make kc-sync-realms")[0] == [resume]
    assert _stopped(tmp_path / "e", "make kc-smtp")[0] == [backup + "bash ~/hisar/infra/host/update.sh --full"]
    assert _stopped(tmp_path / "f", "")[0] == []


def test_full_update_without_new_commits_opens_no_window(tmp_path):
    p = plan([])
    assert not (p.maintenance or p.drain or p.vault)
    rc, _, out = _window(tmp_path, "FULL=1; PLAN_DRAIN=0; PLAN_MAINTENANCE=0; window_plan; echo $PLAN_MAINTENANCE\n")
    assert rc == 0 and out.strip() == "0", out


def test_resumed_run_keeps_the_state_when_the_build_fails(tmp_path):
    """Önceki koşu servisleri kapatmış olabilir; kayıt silinirse sonraki güncelleme bunu bilemez."""
    commands, out = _stopped(tmp_path / "r", "make sandbox-image", RESUME_DRAIN_STATE="1")
    assert _state(tmp_path / "r").exists() and "önceki koşudan kapalı olabilir" in out
    assert "eski kodla çalışıyor" not in out and commands[0].endswith("--resume-drain-state"), out


def test_resumed_run_names_the_first_backup(tmp_path):
    """Pencere içindeki ve sürdürme koşusundaki yedek göçmüş Keycloak verisini taşır; ad ilk koşudan gelir."""
    block = _update_part("\nKC_BEFORE=", '\nif [[ $CLEAN == 1 ]]; then\n  adim "Temiz')
    body = ('PREV=abc1234; STAMP=s; CLEAN=0\ndc() { [[ "$*" == *keycloak* ]] && echo "$KC@sha256:x" || echo healthy; }\n'
            f'{RESUME_HEAD}\n{block}\necho "$RERUN"\n')
    first = ""
    for name in ("20270102-101500", "20270102-120000"):
        (tmp_path / "backups" / name).mkdir(parents=True)
        rc, _, out = _window(tmp_path, body, KC=f"kc:{name}", GUNCELLE_YEDEK=first)
        assert rc == 0, out
        shown = next(line for line in out.splitlines() if "GERİ DÖNÜŞ yedeği" in line).split(": ", 1)[1]
        first = first or shown
        assert shown == first and first.endswith("backups/20270102-101500 (Keycloak: kc:20270102-101500)"), out
        assert f"GUNCELLE_YEDEK='{first}' GUNCELLE_PREV=abc1234" in out, out


def test_realm_sync_runs_from_the_new_image():
    """Çalışan ops-api eski kod olabilir, pencerede hiç yoktur: tek seferlik konteyner (OPS_RUN)."""
    make = (INFRA_DIR / "Makefile").read_text(encoding="utf-8")
    recipe = make[make.index("\nkc-sync-realms:"):].split("\n\n")[0]
    assert "$(OPS_RUN) apps.ops_api.cli realms-sync" in recipe and "$(OPS_CLI)" not in recipe


def test_first_backup_is_taken_before_the_core_starts():
    """Doğru yedek çekirdekten (Keycloak göçünden) önce alınandır; pencerenin hata iletisi de onu yazar."""
    lines = (HOST / "update.sh").read_text(encoding="utf-8").splitlines()
    assert next(i for i, line in enumerate(lines) if "GERİ DÖNÜŞ yedeği" in line) < lines.index("make up")
    assert "FIRST_BACKUP" in (HOST / "window.sh").read_text(encoding="utf-8")


@pytest.mark.parametrize(("root", "command"), [("1", "check-core"), ("0", "check")])
def test_env_check_defers_identities_only_when_bootstrap_will_run(tmp_path, root, command):
    """GH adım 2: kök varsa kimlik dosyalarını vault_setup yazar (Plan'dan önce check-core); kök yoksa tam check."""
    body = 'python3() { call "python3 $*"; }\nenv_check\necho "geçti"\n'
    rc, calls, out = _window(tmp_path, body, ROOT=root)
    assert rc == 0 and calls == [f"python3 env_secrets.py {command}"] and "geçti" in out, out
    (tmp_path / "calls.log").write_text("")
    rc, calls, out = _window(tmp_path, body, ROOT=root, FAIL_ON=f"python3 env_secrets.py {command}")
    assert rc != 0 and "geçti" not in out, out                      # yalın çağrı: set -e durdurur


def test_upgrade_runbook_never_pulls_before_update():
    """KD adım 3: docs/16 › Sürüm yükseltme kod bloklarında update.sh'den önce `git pull` yok (kod önceden çekilirse
    plan boş fark görür, kasa adımı ve pencere atlanır). Bölüm ya da update.sh satırı bulunamazsa kırmızı."""
    lines = (REPO / "docs" / "16-uretim-gecisi.md").read_text(encoding="utf-8").splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith("## Sürüm yükseltme")]
    assert len(starts) == 1, "docs/16'da '## Sürüm yükseltme' bölümü yok ya da birden çok"
    end = next((i for i in range(starts[0] + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    code, fenced = [], False
    for line in lines[starts[0] + 1:end]:
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif fenced:
            code.append(line)
    update = next((i for i, line in enumerate(code) if "host/update.sh" in line), None)
    assert update is not None, "Sürüm yükseltme kod bloklarında host/update.sh çağrısı yok"
    assert not [line for line in code[:update] if "git pull" in line]


# --- Kasa adımları (KD; infra/host/vault.sh) — gerçek işlev, gerçek git -------------------------------------------
GIT = ("git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main")
RERUN = "bash ~/hisar/infra/host/update.sh --drain"


def _g(cwd: Path, *args: str) -> str:
    env = {"PATH": os.environ["PATH"], "HOME": str(cwd), "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run([*GIT, *args], cwd=cwd, capture_output=True, text=True, check=True, env=env).stdout.strip()


def _commit(work: Path, path: str, content: str | None) -> str:
    """Kökene (work → origin) tek dosyalık commit; content None ise dosya silinir."""
    target = work / path
    if content is None:
        _g(work, "rm", "-q", path)
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        _g(work, "add", path)
    _g(work, "commit", "-q", "-m", f"değişiklik: {path}")
    _g(work, "push", "-q", "origin", "main")
    return _g(work, "rev-parse", "HEAD")


@pytest.fixture
def repos(tmp_path) -> tuple[Path, Path]:
    """Çıplak köken + yazan kopya + sunucu klonu (upstream bağlı); affected.py depodakinin kopyası."""
    origin, work, clone = tmp_path / "origin.git", tmp_path / "work", tmp_path / "clone"
    _g(tmp_path, "init", "-q", "--bare", str(origin))
    _g(tmp_path, "clone", "-q", str(origin), str(work))
    (work / "infra" / "host").mkdir(parents=True)
    (work / "infra" / "host" / "affected.py").write_text((HOST / "affected.py").read_text(encoding="utf-8"))
    (work / "infra" / "openbao").mkdir()
    (work / "infra" / "openbao" / "services.toml").write_text("# ilk\n")
    _g(work, "add", ".")
    _g(work, "commit", "-q", "-m", "ilk")
    _g(work, "push", "-q", "-u", "origin", "main")
    _g(tmp_path, "clone", "-q", str(origin), str(clone))
    return work, clone


def _guard(tmp_path, clone: Path, **env: str) -> tuple[int, list[str], str]:
    return _window(tmp_path, f'incoming_vault_guard "{RERUN}"\necho "UP=$UPSTREAM"\n', infra=clone / "infra", **env)


def _untouched(clone: Path, head: str) -> None:
    assert _g(clone, "rev-parse", "HEAD") == head and _g(clone, "status", "--porcelain") == ""


def test_vault_change_without_root_stops_before_pulling(tmp_path, repos):
    work, clone = repos
    head = _g(clone, "rev-parse", "HEAD")
    _commit(work, "infra/openbao/services.toml", "# yeni servis\n")
    rc, calls, out = _guard(tmp_path, clone, ROOT="0")
    assert rc != 0 and "UP=" not in out, out
    _untouched(clone, head)
    assert not [c for c in calls if c.startswith(("make", "dc"))]
    assert "Kod çekilmedi." in out and "Hiçbir servis değişmedi." in out
    steps = [out.index("make bao-root "), out.index(f"3) {RERUN}\n"), out.index("make bao-root-revoke")]
    assert steps == sorted(steps) and "--full" not in out


def test_vault_guard_passes_with_root_or_without_vault_change(tmp_path, repos):
    work, clone = repos
    head = _g(clone, "rev-parse", "HEAD")
    upstream = _commit(work, "infra/openbao/services.toml", "# yeni servis\n")
    rc, _, out = _guard(tmp_path, clone, ROOT="1")
    assert rc == 0 and f"UP={upstream}" in out, out
    _untouched(clone, head)                                         # guard çekmez; çekme update.sh'te merge ile
    upstream = _commit(work, "docs/x.md", "belge\n")
    _g(clone, "fetch", "-q")
    _g(clone, "merge", "-q", "--ff-only", "@{u}~1")                 # kasa değişikliği alınmış, kalan yalnızca belge
    rc, _, out = _guard(tmp_path, clone, ROOT="0")
    assert rc == 0 and f"UP={upstream}" in out, out                 # gereksiz durma yok


@pytest.mark.parametrize("broken", [None, "def (:\n"], ids=["deleted", "syntax_error"])
def test_broken_incoming_plan_stops_before_pulling(tmp_path, repos, broken):
    work, clone = repos
    head = _g(clone, "rev-parse", "HEAD")
    _commit(work, "infra/host/affected.py", broken)
    for root in ("0", "1"):
        rc, calls, out = _guard(tmp_path, clone, ROOT=root)
        assert rc != 0 and "UP=" not in out, out
        _untouched(clone, head)
        assert not [c for c in calls if c.startswith(("make", "dc"))]


@pytest.mark.parametrize("root", ["0", "1"])
def test_require_root_reads_plan_without_default(tmp_path, root):
    rc, _, out = _window(tmp_path, f'require_root_for_vault "{RERUN}"\necho "geçti"\n', ROOT=root)
    assert rc != 0 and "geçti" not in out and "PLAN_VAULT" in out, out


@pytest.mark.parametrize("window", [True, False], ids=["inside_window", "outside_window"])
def test_vault_setup_imports_after_bootstrap_before_up_app(tmp_path, window):
    def calls_for(vault: bool, root: str) -> list[str]:
        if window:
            rc, calls, out = _run(tmp_path, drain=False, vault=vault, ROOT=root)
        else:
            rc, calls, out = _window(tmp_path, f"PLAN_VAULT={int(vault)}; vault_setup; make up-app\n", ROOT=root)
        assert rc == 0, out
        (tmp_path / "calls.log").write_text("")
        (tmp_path / "built").unlink(missing_ok=True)
        return calls
    calls = calls_for(True, "1")
    assert calls.index("make bao-bootstrap") < calls.index("make bao-import") < calls.index("make up-app")
    calls = calls_for(False, "1")
    assert "make bao-bootstrap" in calls and "make bao-import" not in calls
    calls = calls_for(False, "0")
    assert not {"make bao-bootstrap", "make bao-import"} & set(calls) and "make up-app" in calls


def test_second_stage_guard_keeps_prev(tmp_path):
    """update.sh'teki 2. aşama satırı olduğu gibi koşar: kod çekilmiştir, yeniden koşu komutu PREV'i taşır."""
    lines = [line.strip() for line in (HOST / "update.sh").read_text(encoding="utf-8").splitlines()]
    code = "\n".join(next(line for line in lines if line.startswith(start))
                     for start in ("RERUN=", "require_root_for_vault "))
    body = f"set -- --drain; PREV=abc1234; STAMP=20261126-0900; PLAN_VAULT=1\n{code}\n"
    rc, calls, out = _window(tmp_path, body, ROOT="0")
    assert rc != 0 and calls == [], out
    assert "3) GUNCELLE_PREV=abc1234 GUNCELLE_STAMP=20261126-0900 bash ~/hisar/infra/host/update.sh --drain" in out
    assert "Kod çekilmedi." not in out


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
