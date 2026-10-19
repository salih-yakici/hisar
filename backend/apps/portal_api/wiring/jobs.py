"""portal-api bağlaması — zamanlanmış işler (portal-api süreç içi) (M6 adım 6): servislerin somut kurulumu.
Altyapı sağlayıcıları `apps/portal_api/dependencies.py`'de."""
from apps.portal_api.config import get_portal_settings
from apps.portal_api.dependencies import get_model_catalog, tenant_scope
from apps.portal_api.views.integrity_service import DanglingReferences
from apps.portal_api.wiring.connections import _catalog_refresher
from hisar_core import metrics
from hisar_core.durable import DbosRetention
from hisar_core.jobs import Schedule
from hisar_core.limits import Limit
from modules.harness.services.task_digest import TaskDigest
from modules.inference.adapters.litellm_models import LiteLLMModels
from modules.inference.adapters.pg_model_prices import PgModelPriceLog
from modules.inference.adapters.pg_reconcile_log import PgReconcileLog
from modules.inference.services.reconciler import ModelReconciler
from modules.platform.adapters.litellm_admin import LiteLLMAdmin
from modules.platform.adapters.litellm_guardrails import LiteLLMGuardrails
from modules.platform.adapters.pg_signup_directory import PgTenantDirectory
from modules.platform.services.guardrail_reconciler import GuardrailReconciler
from modules.platform.workflows.retention import IdempotencyRetention


def build_schedules(state) -> list[Schedule]:
    """portal-api'nin zamanlanmış işleri (DBOS, H17): idempotency saklama, araç kataloğu yenileme."""
    directory = PgTenantDirectory(state.sessions)
    scope = tenant_scope(state)
    retention = DbosRetention(state.jobs_client, state.limit_defaults[Limit.DBOS_RETENTION_DAYS])
    return [Schedule("platform.idempotency_retention", "*/5 * * * *", IdempotencyRetention(directory, scope).run),
            Schedule("platform.dbos_retention", "17 3 * * *", retention.run),
            Schedule("platform.dangling_references", "*/15 * * * *", DanglingReferences(directory, scope).run),
            Schedule("connections.refresh_tools", "23 * * * *", _catalog_refresher(state)),
            Schedule("inference.reconcile_models", "*/5 * * * *", build_model_reconciler(state.http, state.engine).run),
            Schedule("harness.task_digest", "0 6 * * 1", TaskDigest(directory, scope).run),   # OT O4: pazartesi
            Schedule("platform.reconcile_guardrails", "*/10 * * * *",
                     build_guardrail_reconciler(state.http, state.sessions, scope, state.guardrail_pack).sync)]


def build_model_reconciler(http, engine) -> ModelReconciler:
    """Model uzlaştırıcısı (H18): LiteLLM = katalog + güncel fiyat; katalog dışı model silinir. Zamanlanmış iş ve
    `make models-sync`; ana anahtar yalnızca portal-api'de (security Z4)."""
    s = get_portal_settings()
    cat = get_model_catalog()
    master = s.litellm_master_key or ""
    return ModelReconciler(cat, PgModelPriceLog(engine),
                           LiteLLMModels(http, base_url=s.litellm_base_url, master_key=master),
                           LiteLLMAdmin(http, base_url=s.litellm_base_url, master_key=master, models=cat),
                           PgReconcileLog(engine), metrics.observe_reconciled)


def build_guardrail_reconciler(http, sessions, scope, pack) -> GuardrailReconciler:
    """Koruma uzlaştırıcısı (KR): kayıtlı ayar → LiteLLM; etkin olmayan kurumun koruyucusu silinir. Zamanlanmış iş ve
    `make guardrails-sync` (ops CLI); ana anahtar yalnızca sunucu süreçlerinde (security Z4)."""
    s = get_portal_settings()
    gateway = LiteLLMGuardrails(http, base_url=s.litellm_base_url, master_key=s.litellm_master_key or "")
    return GuardrailReconciler(PgTenantDirectory(sessions), scope, gateway, pack, metrics.observe_guardrails)
