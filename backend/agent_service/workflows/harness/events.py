"""harness'in olay tüketicileri (H20 adım 8c): runs-worker'da, `harness-events` kuyruğu.

`conversations.thread_deleted` → thread'in harness'teki izi temizlenir, tek DBOS transaction'ında (kiracı bağlamı):
- kuyruktaki ve süren koşu iptal (`interrupted`, `cancelled`); kuyruktaki hiç başlamaz, sürenin sonucu yazılmaz. Bu
  satırlar kalır (koşucu sonucunu yazmaya çalıştığında satırı bulsun), saklama süresiyle gider;
- thread'in öteki koşuları (girdi ve çıktı içerikleri) silinir;
- karar verilmemiş onaylar silinir (karar verilmiş olanlar denetim için kalır);
- checkpoint'ler (thread'in durumu ve iletileri) silinir.
Olay iki kez gelse de sonuç aynı. Yalnızca kimlik taşır.
"""
from __future__ import annotations

from uuid import UUID

from dbos import DBOS
from sqlalchemy import text

from agent_service.ports import ON_THREAD_DELETED
from hisar_core.durable import datasource


@datasource.transaction
async def _purge_thread(tenant_id: str, thread_id: str) -> int:
    s, params = datasource.session(), {"t": UUID(tenant_id), "th": UUID(thread_id), "ths": thread_id}
    active = [r.id for r in await s.execute(text("""
        UPDATE runs SET status = 'interrupted', error_code = 'cancelled', key_sealed = NULL, input_files = NULL,
               command = NULL
         WHERE tenant_id = :t AND thread_id = :th AND status IN ('pending', 'running') RETURNING id"""), params)]
    removed = (await s.execute(text("""
        DELETE FROM runs WHERE tenant_id = :t AND thread_id = :th AND id <> ALL(CAST(:keep AS uuid[]))"""),
        params | {"keep": active})).rowcount or 0
    await s.execute(text("""
        DELETE FROM mcp_pending_actions WHERE tenant_id = :t AND thread_id = :ths AND status = 'pending'"""), params)
    await s.execute(text("DELETE FROM checkpoint_writes WHERE tenant_id = :t AND thread_id = :ths"), params)
    await s.execute(text("DELETE FROM checkpoint_blobs WHERE tenant_id = :t AND thread_id = :ths"), params)
    await s.execute(text("DELETE FROM checkpoints WHERE tenant_id = :t AND thread_id = :ths"), params)
    return removed + len(active)


@DBOS.workflow(name=ON_THREAD_DELETED)
async def on_thread_deleted(tenant_id: str, thread_id: str) -> int:
    return await _purge_thread(tenant_id, thread_id)
