"""harness'in olay tüketicileri (H20 adım 8c): runs-worker'da, `harness.events` kuyruğu.

`conversations.thread_deleted` → thread'in harness'teki izi temizlenir, tek DBOS transaction'ında (kiracı bağlamı):
- kuyruktaki ve süren koşu iptal (`interrupted`, `cancelled`); kuyruktaki hiç başlamaz, sürenin sonucu yazılmaz. Bu
  satırlar kalır (koşucu sonucunu yazmaya çalıştığında satırı bulsun), saklama süresiyle gider;
- thread'in öteki koşuları (girdi ve çıktı içerikleri) silinir;
- karar verilmemiş onaylar silinir (karar verilmiş olanlar denetim için kalır);
- checkpoint'ler (thread'in durumu ve iletileri) silinir.
`platform.user_removed` (AM5) → kişisel bellek ve ayar, karar bekleyen onayları ve onların checkpoint'i gider.
`studio.assistant_slug_retired` (AM5) → asistanın belleği ve kullanıcıların o asistandaki notları gider.
`marketplace.installation_removed` (MP adım 4b) → kurulu ajanın (`agent:<kısa ad>`) karar bekleyen onayları silinir;
karar verilmiş onaylar ve koşu özetleri kalır.
Olay iki kez gelse de sonuç aynı. Yalnızca kimlik taşır.
"""
from __future__ import annotations

from uuid import UUID

from dbos import DBOS, DBOSConfiguredInstance
from sqlalchemy import text

from hisar_core.db import affected
from hisar_core.durable import INSTANCE_NAME, datasource
from modules.harness.contract import (
    EVENTS_CLASS,
    ON_ASSISTANT_SLUG_RETIRED,
    ON_INSTALLATION_REMOVED,
    ON_THREAD_DELETED,
    ON_USER_REMOVED,
)
from modules.harness.services.long_memory import assistant_namespace, settings_namespace, user_namespace, user_prefix


@datasource.transaction
async def _purge_thread(tenant_id: str, thread_id: str) -> int:
    s, params = datasource.session(), {"t": UUID(tenant_id), "th": UUID(thread_id), "ths": thread_id}
    active = [r.id for r in await s.execute(text("""
        UPDATE runs SET status = 'interrupted', error_code = 'cancelled', key_sealed = NULL, input_files = NULL,
               command = NULL
         WHERE tenant_id = :t AND thread_id = :th AND status IN ('pending', 'running') RETURNING id"""), params)]
    removed = (await affected(s, text("""
        DELETE FROM runs WHERE tenant_id = :t AND thread_id = :th AND id <> ALL(CAST(:keep AS uuid[]))"""),
        params | {"keep": active}))
    await s.execute(text("""
        DELETE FROM mcp_pending_actions WHERE tenant_id = :t AND thread_id = :ths AND status = 'pending'"""), params)
    await s.execute(text("DELETE FROM checkpoint_writes WHERE tenant_id = :t AND thread_id = :ths"), params)
    await s.execute(text("DELETE FROM checkpoint_blobs WHERE tenant_id = :t AND thread_id = :ths"), params)
    await s.execute(text("DELETE FROM checkpoints WHERE tenant_id = :t AND thread_id = :ths"), params)
    return removed + len(active)


@datasource.transaction
async def _forget_user_memory(tenant_id: str, subject: str) -> int:
    s, t = datasource.session(), UUID(tenant_id)
    removed = (await affected(s, text("""
        DELETE FROM store WHERE tenant_id = :t AND (prefix LIKE :notes OR prefix = :settings)"""),
        {"t": t, "notes": ".".join(user_prefix(tenant_id, subject)) + ".%",
         "settings": ".".join(settings_namespace(tenant_id, subject))}))
    # Karar bekleyen kart ve durdurulmuş koşunun durumu da not ve argüman metni taşır; kararı verecek kişi yok
    threads = [r.thread_id for r in await s.execute(text("""
        DELETE FROM mcp_pending_actions WHERE tenant_id = :t AND user_subject = :s AND status = 'pending'
        RETURNING thread_id"""), {"t": t, "s": subject}) if r.thread_id]
    params = {"t": t, "th": threads}
    await s.execute(text("DELETE FROM checkpoint_writes WHERE tenant_id = :t AND thread_id = ANY(:th)"), params)
    await s.execute(text("DELETE FROM checkpoint_blobs WHERE tenant_id = :t AND thread_id = ANY(:th)"), params)
    await s.execute(text("DELETE FROM checkpoints WHERE tenant_id = :t AND thread_id = ANY(:th)"), params)
    # Kullanım raporu (KK): koşu satırları kalır (kurum toplamı bozulmaz), kişinin kimliği gider
    runs = list((await s.execute(text(
        "UPDATE runs SET user_subject = NULL WHERE tenant_id = :t AND user_subject = :s RETURNING id"),
        {"t": t, "s": subject})).scalars())
    # Koşu ayrıntısı (KAY K9): ayrı deyim, satır kilidini beklerken yazılan ayrıntıyı da görür
    await s.execute(text("DELETE FROM run_details WHERE tenant_id = :t AND run_id = ANY(:r)"), {"t": t, "r": runs})
    return removed


@datasource.transaction
async def _forget_assistant_memory(tenant_id: str, slug: str) -> int:
    scope = user_namespace(tenant_id, "", slug)[-1]
    return (await affected(datasource.session(), text("""
        DELETE FROM store WHERE tenant_id = :t AND (prefix = :shared OR prefix LIKE :notes)"""),
        {"t": UUID(tenant_id), "shared": ".".join(assistant_namespace(tenant_id, slug)),
         "notes": f"user.{tenant_id}.%.{scope}"}))


@datasource.transaction
async def _drop_installation_approvals(tenant_id: str, slug: str) -> int:
    return (await affected(datasource.session(), text("""
        DELETE FROM mcp_pending_actions WHERE tenant_id = :t AND assistant_slug = :a AND status = 'pending'"""),
        {"t": UUID(tenant_id), "a": f"agent:{slug}"}))


@DBOS.dbos_class(class_name=EVENTS_CLASS)
class HarnessEvents(DBOSConfiguredInstance):
    """Bağlamada (apps.agent_service.runs_worker) `launch`'tan önce kurulur; temizlik DBOS transaction'larında
    (kiracı bağlamı)."""

    def __init__(self) -> None:
        super().__init__(INSTANCE_NAME)

    @DBOS.workflow(name=ON_THREAD_DELETED)
    async def on_thread_deleted(self, tenant_id: str, thread_id: str) -> int:
        return await _purge_thread(tenant_id, thread_id)

    @DBOS.workflow(name=ON_USER_REMOVED)
    async def on_user_removed(self, tenant_id: str, subject: str) -> int:
        """Üye silindi (AM5, KVKK): kişisel belleği ve ayarı gider, koşu kayıtlarından kimliği (KK) ve koşularının
        ayrıntısı (KAY) silinir. Yalnızca
        kimlik taşır."""
        return await _forget_user_memory(tenant_id, subject)

    @DBOS.workflow(name=ON_ASSISTANT_SLUG_RETIRED)
    async def on_assistant_slug_retired(self, tenant_id: str, slug: str) -> int:
        return await _forget_assistant_memory(tenant_id, slug)

    @DBOS.workflow(name=ON_INSTALLATION_REMOVED)
    async def on_installation_removed(self, tenant_id: str, slug: str) -> int:
        return await _drop_installation_approvals(tenant_id, slug)
