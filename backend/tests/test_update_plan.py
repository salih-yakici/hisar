"""Sürüm yükseltme planı (infra/host/etkilenen.py): değişen dosyaya göre yalnızca etkilenen adımlar; tanınmayan yol
tam güncelleme. Her güncellemede koşan adımlar (yedek, göç, senkron, denetim) update.sh'ta koşulsuz."""
import importlib.util
import sys

from hisar_core.config import INFRA_DIR

_spec = importlib.util.spec_from_file_location("etkilenen", INFRA_DIR / "host" / "etkilenen.py")
etkilenen = importlib.util.module_from_spec(_spec)
sys.modules["etkilenen"] = etkilenen          # dataclass modülünü sys.modules'ta arar
_spec.loader.exec_module(etkilenen)
plan = etkilenen.plan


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
    assert "PLAN_TAM=1" in etkilenen.shell(p) and "PLAN_BILINMEYEN='infra/yeni-bilesen/ayar.yml'" in etkilenen.shell(p)
