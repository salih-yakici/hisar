from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from hisar_core.config import get_settings

_SET_TENANT = text("SELECT set_config('app.tenant_id', :t, true)")


def make_engine(url: str | None = None, **kwargs) -> AsyncEngine:
    url = url or get_settings().database_url
    if not url:
        raise RuntimeError("DATABASE_URL tanımlı değil (infra/.env)")
    # 3. tur Z2: hata mesajında SQL parametreleri (e-posta, 1.3'te doküman metni) olmasın
    kwargs.setdefault("hide_parameters", True)
    return create_async_engine(url, **kwargs)


@asynccontextmanager
async def tenant_session(
    sessionmaker: async_sessionmaker[AsyncSession], tenant_id: UUID
) -> AsyncIterator[AsyncSession]:
    """Kiracı bağlamlı işlem. Bağlam işlem sonunda düşer, havuzdaki bağlantıya sızmaz.

    SET LOCAL bind parametresi almaz; set_config(..., true) onun parametreli
    eşdeğeridir. Değeri SQL metnine gömmek enjeksiyon açığı olur.
    """
    async with sessionmaker() as s, s.begin():
        await s.execute(_SET_TENANT, {"t": str(tenant_id)})
        yield s
