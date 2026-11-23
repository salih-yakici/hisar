import logging
from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

import psycopg
from sqlalchemy import CursorResult, Engine, Executable, create_engine, event, make_url, text
from sqlalchemy.engine import Dialect
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import ConnectionPoolEntry

from hisar_core.config import db_credentials, get_settings, required
from hisar_core.vault import DbCredentials

_SET_TENANT = text("SELECT set_config('app.tenant_id', :t, true)")
log = logging.getLogger("hisar.db")


def _rotating_credentials(url: str) -> DbCredentials | None:
    """Uygulama adresi (DATABASE_URL) kasadaki parolayla mı açılır (SR); başka adres (hisar_ops, göç) statik."""
    app = get_settings().database_url
    same = bool(app) and make_url(url).render_as_string(hide_password=False) == make_url(app).render_as_string(
        hide_password=False)
    return db_credentials() if same else None


def vault_credentials(url: str | None) -> DbCredentials | None:
    """Adres kasadaki parolayla açılıyorsa kimlik kaynağı (okuma iş parçacığı başlamış); değilse None. SQLAlchemy
    dışındaki havuzlar (LangGraph checkpoint, psycopg) bağlantı başına bundan okur."""
    creds = _rotating_credentials(url) if url else None
    if creds:
        creds.start()
    return creds


def _use_credentials(engine: Engine, creds: DbCredentials) -> None:
    """Her yeni bağlantı güncel parolayla (SR). Bağlantı kurulamazsa (`psycopg.OperationalError`; bağlantı hatasında
    SQLSTATE gelmez) parola yeniden okunur; yalnızca gerçekten değiştiyse (döndürme anında eski parola) bir kez daha
    denenir ve uyarı loglanır. Başka hata ve değişmemiş parola olduğu gibi yükselir; açık bağlantılar döndürmeden
    etkilenmez."""
    creds.start()

    @event.listens_for(engine, "do_connect")
    def _connect(dialect: Dialect, conn_rec: ConnectionPoolEntry, cargs: tuple[Any, ...],
                 cparams: dict[str, Any]) -> DBAPIConnection:
        cparams["user"], cparams["password"] = creds.current()
        try:
            return dialect.connect(*cargs, **cparams)
        except psycopg.OperationalError:
            if not creds.reread():
                raise
            log.warning("db.connect_retried_rotated_password", extra={"service": creds.role})
            cparams["user"], cparams["password"] = creds.current()
            return dialect.connect(*cargs, **cparams)


def make_engine(url: str | None = None, **kwargs: Any) -> AsyncEngine:
    url = required(url or get_settings().database_url, "DATABASE_URL")
    # 3. tur Z2: hata mesajında SQL parametreleri (e-posta, 1.3'te doküman metni) olmasın
    kwargs.setdefault("hide_parameters", True)
    creds = _rotating_credentials(url)
    engine = create_async_engine(url, **kwargs)
    if creds:
        _use_credentials(engine.sync_engine, creds)
    return engine


def make_sync_engine(url: str, **kwargs: Any) -> Engine | None:
    """DBOS sistem veritabanı (eşzamanlı, psycopg) için aynı kimlik kaynağı; kasa parolası yoksa None (DBOS adresten
    kendi motorunu kurar)."""
    creds = _rotating_credentials(url)
    if not creds:
        return None
    engine = create_engine(make_url(url).set(drivername="postgresql+psycopg"), hide_parameters=True,
                           pool_pre_ping=True, **kwargs)
    _use_credentials(engine, creds)
    return engine


@asynccontextmanager
async def tenant_session(
    sessionmaker: async_sessionmaker[AsyncSession], tenant_id: UUID
) -> AsyncGenerator[AsyncSession]:
    """Kiracı bağlamlı işlem. Bağlam işlem sonunda düşer, havuzdaki bağlantıya sızmaz.

    SET LOCAL bind parametresi almaz; set_config(..., true) onun parametreli
    eşdeğeridir. Değeri SQL metnine gömmek enjeksiyon açığı olur.
    """
    async with sessionmaker() as s, s.begin():
        await s.execute(_SET_TENANT, {"t": str(tenant_id)})
        yield s


async def affected(session: AsyncSession, statement: Executable, params: Mapping[str, object] | None = None) -> int:
    """DML (UPDATE / DELETE / INSERT) çalıştırır, etkilenen satır sayısını döner. `AsyncSession.execute` dönüşünü
    `Result` diye tipler; DML'de sürücü `CursorResult` verir (`rowcount` yalnızca onda)."""
    result = await session.execute(statement, params)
    if not isinstance(result, CursorResult):
        raise TypeError(f"DML sonucu CursorResult değil: {type(result).__name__}")
    return result.rowcount
