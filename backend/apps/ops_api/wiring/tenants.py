"""Kurum, geçit ve MCP komutlarının bağlaması: onay kuyruğu, takım hız sınırı eşitlemesi, LiteLLM yönetim istemcisi,
eski kurum koruyucularının temizliği."""
import uuid

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from apps.ops_api.config import OpsSettings, get_operator_settings
from apps.ops_api.dependencies import build_mcp, build_provisioning
from apps.shared.wiring.jobs import build_model_reconciler
from hisar_core import durable
from modules.connections.adapters.pg_review_queue import PgOpsMcpQueue
from modules.inference.adapters.toml_catalog import catalog
from modules.platform.adapters.litellm_admin import LiteLLMAdmin
from modules.platform.adapters.litellm_guardrail_cleanup import LiteLLMCleanupCounts, LiteLLMGuardrailCleanup
from modules.platform.adapters.pg_ops import PgOpsDirectory
from modules.platform.contract import TenantStatus

# Koddan kalkan zamanlamalar: `apply_schedules` yalnızca koddakini yazar, kalkanı sistem veritabanından silmez
RETIRED_SCHEDULES = ("platform.reconcile_guardrails",)      # KS adım 21: kurum koruyucu uzlaştırıcısı (KR)


def gateway_admin(http: httpx.AsyncClient, s: OpsSettings) -> LiteLLMAdmin:
    """LiteLLM yönetim istemcisi ana anahtarla (operatör süreci, SG F1.8)."""
    return LiteLLMAdmin(http, base_url=s.litellm_base_url, master_key=s.litellm_master_key or "",
                        models=catalog(s.models_file, s.model_backend))


async def sync_models(http: httpx.AsyncClient, app_engine: AsyncEngine, s: OpsSettings) -> tuple[int, list[str]]:
    """Uzlaştırıcıyla aynı iş (H18): LiteLLM = katalog + güncel fiyat, katalog dışı model silinir, kurum takımlarının
    izni ve indeksleme anahtarı katalogdaki adlara. (değişiklik sayısı, kurumların gördüğü model adları)."""
    changes = await build_model_reconciler(http, app_engine, s).run()
    return changes, list(catalog(s.models_file, s.model_backend).customer_names())


async def review_mcp(app_engine: AsyncEngine, ro_engine: AsyncEngine, connection_id: uuid.UUID, *, approve: bool,
                     actor: str, note: str | None) -> tuple[uuid.UUID, str] | None:
    """MCP bağlantı onayı (ADR-021): (bağlantı, yeni durum); bağlantı yoksa None."""
    tenant_id = await PgOpsMcpQueue(ro_engine).tenant_of(connection_id)
    if tenant_id is None:
        return None
    async with httpx.AsyncClient(timeout=get_operator_settings().ops_http_timeout_s) as http:
        reviewed = await build_mcp(http, app_engine).review(tenant_id, connection_id, approve=approve, actor=actor,
                                                            note=note)
    return reviewed.id, reviewed.status


async def sync_team_limits(http: httpx.AsyncClient, app_engine: AsyncEngine, ro_engine: AsyncEngine,
                           tenant: str | None) -> int:
    """Kurumların team_tpm / team_rpm kısıtları → LiteLLM takımları (Y12); tek kurum ya da etkin ve askıdakilerin
    hepsi. Eşitlenen kurum sayısı."""
    ids = [uuid.UUID(tenant)] if tenant else [
        r["tenant_id"] for r in await PgOpsDirectory(ro_engine).list()
        if r["status"] in (TenantStatus.ACTIVE.value, TenantStatus.SUSPENDED.value)]
    svc = build_provisioning(http, app_engine)
    return len([i for i in ids if await svc.sync_team_limits(i)])


async def cleanup_guardrails(http: httpx.AsyncClient, s: OpsSettings) -> LiteLLMCleanupCounts:
    """`make guardrails-sync` (KS adım 21, tek seferlik, yeniden uygulanabilir): eski kurum koruyucuları, politikaları
    ve bağları LiteLLM'den ana anahtarla; kalkan uzlaştırıcının DBOS zamanlaması sistem veritabanından."""
    done = await LiteLLMGuardrailCleanup(http, base_url=s.litellm_base_url, master_key=s.litellm_master_key or "").run()
    client = durable.make_client()
    try:
        for name in RETIRED_SCHEDULES:
            await client.delete_schedule_async(name)          # yoksa işlem yok
    finally:
        client.destroy()
    return done
