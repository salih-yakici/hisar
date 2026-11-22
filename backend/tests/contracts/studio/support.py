"""studio sözleşme testlerinin ortak yardımcıları: asistan kurma (kurum işleminde, studio deposuyla) ve Postgres
tarafında testin kurduğu asistanları silme (paylaşılan veritabanı; tohum kurumlarda iz kalmasın)."""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from modules.studio.contract import Assistant, Definition, fingerprint

DEF = Definition("strong", "Sözleşme talimatı", ())


class Made:
    """Testin kurduğu asistanlar: `new` depoyla kurar, `track` servisle kurulanı silinecekler listesine ekler."""

    def __init__(self, side) -> None:
        self._side, self.ids = side, []

    def track(self, tenant: UUID, assistant_id: UUID) -> None:
        self.ids.append((tenant, assistant_id))

    async def new(self, tenant: UUID | None = None, name: str | None = None, definition: Definition = DEF,
                  template: tuple[str, int] | None = None, publish: bool = False) -> Assistant:
        tenant = tenant or self._side.acme
        slug = f"soz-{uuid4().hex[:10]}"
        async with self._side.scope(tenant) as uow:
            aid = await uow.assistants.create(slug, name or f"Sözleşme {slug}", None, *(template or (None, None)),
                                              definition, None)
            self.track(tenant, aid)
            if publish:
                await uow.assistants.add_version(aid, definition, (), {}, fingerprint(definition, ()), "v1", "test")
            return await uow.assistants.get(aid)


@asynccontextmanager
async def made(side) -> AsyncIterator[Made]:
    m = Made(side)
    try:
        yield m
    finally:
        if not side.fake:
            for tenant, aid in m.ids:
                async with side.scope(tenant) as uow:
                    await uow.assistants.delete(aid)
