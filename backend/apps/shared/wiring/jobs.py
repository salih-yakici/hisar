"""Model uzlaştırıcısının kurulumu (portal-api zamanlanmış işi ve ops-api CLI'ı): ayar çağırandan gelir, süreç
kendi ayarını verir (portal: litellm-admin geçidi; ops: ana anahtar)."""
import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from apps.shared.config import PortalSettings
from apps.shared.wiring.catalog import get_model_catalog
from hisar_core import metrics
from modules.inference.adapters.litellm_models import LiteLLMModels
from modules.inference.adapters.pg_model_prices import PgModelPriceLog
from modules.inference.adapters.pg_reconcile_log import PgReconcileLog
from modules.inference.services.reconciler import ModelReconciler
from modules.platform.adapters.litellm_admin import LiteLLMAdmin


def build_model_reconciler(http: httpx.AsyncClient, engine: AsyncEngine, s: PortalSettings) -> ModelReconciler:
    """Model uzlaştırıcısı (H18): LiteLLM = katalog + güncel fiyat; katalog dışı model silinir. Zamanlanmış iş
    (portal-api: litellm-admin geçidinden, SG F1.8) ve `make models-sync` (ops: ana anahtarla)."""
    cat = get_model_catalog()
    return ModelReconciler(cat, PgModelPriceLog(engine), LiteLLMModels(http, **s.litellm_admin_kwargs()),
                           LiteLLMAdmin(http, **s.litellm_admin_kwargs(), models=cat),
                           PgReconcileLog(engine), metrics.observe_reconciled)
