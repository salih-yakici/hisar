"""LangGraph checkpointer'ı ve store'u: resmî `langgraph-checkpoint-postgres` (`AsyncPostgresSaver`,
`AsyncPostgresStore`), kiracı ayrımı üstünde (göç 0051, 0068; ADR-064, ADR-076).

Kiracı başına küçük bir bağlantı havuzu: her bağlantı açılırken kiracı bağlamı (`app.tenant_id`) bir kez kurulur
(havuzun `configure` geri çağrısı), bağlantı ömrü boyunca değişmez. Paketin sorguları bu bağlantılarla RLS altında
çalışır; eklediği satırın `tenant_id`'si bağlantının kiracısıdır. Paketin içine dokunulmaz (yalnızca açık API).
Havuz boşta kalınca bağlantıları kapanır; süreç kapanırken hepsi kapatılır. Süreç kullanıcısının parolası kasada
döndürüldüğü için (SG F1.6, SR) her yeni bağlantı güncel parolayı alır (`psycopg_pool`'un çağrılabilir `kwargs`'ı);
açık bağlantılar döndürmeden etkilenmez.
"""
from __future__ import annotations

import asyncio
from functools import partial
from typing import Any
from uuid import UUID

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.store.postgres.aio import AsyncPostgresStore
from langgraph.store.postgres.base import PostgresIndexConfig
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool
from sqlalchemy.engine import make_url

from hisar_core.vault import DbCredentials

POOL_IDLE_S = 60.0        # boşta kalan bağlantı kapanır


async def _bind(tenant_id: UUID, conn: AsyncConnection[DictRow]) -> None:
    await conn.execute("SELECT set_config('app.tenant_id', %s, false)", (str(tenant_id),))
    # Kiracı ve ad alanı süzgeci HNSW taramasından sonra: yinelemeli tarama hatırlamayı düşürmez (pgvector 0.8)
    await conn.execute("SELECT set_config('hnsw.iterative_scan', 'strict_order', false)")


def conninfo(database_url: str) -> str:
    """SQLAlchemy adresi (`postgresql+psycopg://…`) → psycopg bağlantı dizesi."""
    return make_url(database_url).set(drivername="postgresql").render_as_string(hide_password=False)


_KWARGS = {"autocommit": True, "row_factory": dict_row, "prepare_threshold": 0}


_Pool = AsyncConnectionPool[AsyncConnection[DictRow]]


def _kwargs(credentials: DbCredentials) -> dict[str, Any]:
    """Yeni bağlantının kimliği: kasadaki güncel parola (SR)."""
    user, password = credentials.current()
    return {**_KWARGS, "user": user, "password": password}


class TenantCheckpointers:
    def __init__(self, conninfo: str, pool_max: int = 5, credentials: DbCredentials | None = None, *,
                 embedding_dims: int | None = None) -> None:
        """`pool_max`: kiracı başına bağlantı (checkpoint işlemleri kısa; eşzamanlılık kapısı ayrıca sınırlar).
        `credentials`: kasadaki güncel parola (SR; adres kullanıcısız), yeni bağlantı başına okunur; verilmezse
        adresteki kimlik. `embedding_dims`: anlamsal dizinli store'un vektör boyu (models.toml gömme modeli; göç 0080
        `vector(N)`); verilmezse store dizinsiz açılabilir, dizinli açılış hata."""
        self._conninfo, self._pool_max, self._creds = conninfo, pool_max, credentials
        self._dims = embedding_dims
        self._pools: dict[UUID, _Pool] = {}
        self._lock = asyncio.Lock()

    async def __call__(self, tenant_id: UUID) -> AsyncPostgresSaver:
        return AsyncPostgresSaver(await self._pool(tenant_id))

    async def store(self, tenant_id: UUID, index: PostgresIndexConfig | None = None) -> AsyncPostgresStore:
        """Uzun süreli bellek (OT O4 görev belleği): aynı kiracı havuzu; paketin `setup()`'ı çağrılmaz (göç 0068)."""
        if index is not None:
            if self._dims is None:
                raise RuntimeError("TenantCheckpointers: anlamsal dizin için embedding_dims gerekli (models.toml)")
            index = {**index, "dims": self._dims}
        return AsyncPostgresStore(await self._pool(tenant_id), index=index,
                                  ttl={"omit_expired": True, "refresh_on_read": False} if index else None)

    async def _pool(self, tenant_id: UUID) -> _Pool:
        pool = self._pools.get(tenant_id)
        if pool is None:
            async with self._lock:
                pool = self._pools.get(tenant_id)
                if pool is None:
                    pool = AsyncConnectionPool(
                        self._conninfo, min_size=0, max_size=self._pool_max, max_idle=POOL_IDLE_S, open=False,
                        connection_class=AsyncConnection[DictRow], configure=partial(_bind, tenant_id),
                        name=f"checkpoint-{tenant_id}",
                        kwargs=partial(_kwargs, self._creds) if self._creds else dict(_KWARGS))
                    await pool.open()
                    self._pools[tenant_id] = pool
        return pool

    async def close(self) -> None:
        pools, self._pools = list(self._pools.values()), {}
        for pool in pools:
            await pool.close()
