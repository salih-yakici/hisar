"""Sunum çizimi (SM; docgen-service, `PresentationRenderer`'ın süreç içi uygulaması).

Sıra: kurumun kısıtları → `Deck` denetimi (slayt tavanı kısıttan; geçersiz yapı `DeckError`, modele araç hatası) →
şablon: `"default"` kurumun varsayılanı, yoksa Hisar şablonu (kabul 1); kimlik yalnızca kurumun kendi kaydı (başka
kurumun kimliği RLS + `tenant_id` süzgeciyle bulunmaz: `presentation_template_not_found`, varlık sızmaz) → saklanan
nesnenin SHA-256'sı satırdakiyle aynı olmalı (security koşul 3) → çizim iş kapısında (`to_thread`, eş zamanlı tavan,
`presentation_render_timeout_s`).

Log: slayt sayısı, süre, boyut; yapı ve metin yok (security koşul 9).
"""
from __future__ import annotations

import hashlib
import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from uuid import UUID

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.docgen.contract import DEFAULT_TEMPLATE, Deck, RenderedDeck
from modules.docgen.domain.deck import check_deck, deck_filename
from modules.docgen.domain.package import TemplateRejectedError
from modules.docgen.ports import DeckDrawer, TemplateObjects, TemplateRecords, TenantLimits
from modules.docgen.services.gate import WorkGate
from modules.docgen.services.templates import NOT_FOUND

log = logging.getLogger("hisar.docgen")

MISMATCH = ("presentation_template_invalid", 422, "Sunum şablonu dosyası kayıtla uyuşmuyor; şablonu yeniden yükleyin")


@dataclass(frozen=True)
class _Source:
    template: bytes
    logo: bytes | None


class RenderService:
    def __init__(self, records: TemplateRecords, objects: TemplateObjects, drawer: DeckDrawer, limits: TenantLimits,
                 gate: WorkGate, default_template: bytes) -> None:
        """`default_template`: Hisar şablonu; açılışta kurum şablonlarıyla aynı denetimden geçmiş baytlar."""
        self._records, self._objects, self._drawer = records, objects, drawer
        self._limits, self._gate, self._default = limits, gate, default_template

    async def render(self, tenant_id: UUID, deck: Deck) -> RenderedDeck:
        limits = await self._limits(tenant_id)
        plans = check_deck(deck, limits[Limit.PRESENTATION_SLIDES_MAX])
        source = await self._source(tenant_id, deck.template)
        started = time.monotonic()
        content = await self._run(lambda: self._drawer.draw(source.template, plans, deck.title, source.logo),
                                  limits, "render")
        log.info("docgen.rendered", extra={"slides": len(plans), "size": len(content),
                                           "duration_ms": round((time.monotonic() - started) * 1000)})
        return RenderedDeck(filename=deck_filename(deck.title), content=content, slide_count=len(plans))

    async def preview_html(self, tenant_id: UUID, deck: Deck) -> str:
        limits = await self._limits(tenant_id)
        plans = check_deck(deck, limits[Limit.PRESENTATION_SLIDES_MAX])
        source = await self._source(tenant_id, deck.template)
        return await self._run(lambda: self._drawer.preview(source.template, plans, deck.title), limits, "preview")

    async def _run[T](self, work: Callable[[], T], limits: Mapping[Limit, int], kind: str) -> T:
        try:
            return await self._gate.run(work, limits[Limit.PRESENTATION_RENDER_TIMEOUT_S], kind)
        except TemplateRejectedError:              # saklanan şablon artık açılamıyor (denetimden geçmişti)
            log.warning("docgen.stored_template_unusable", extra={"kind": kind})
            raise AppError(*MISMATCH) from None

    async def _source(self, tenant_id: UUID, template: UUID | str) -> _Source:
        async with self._records(tenant_id) as repo:
            record = await (repo.get_default() if template == DEFAULT_TEMPLATE else repo.get(_uuid(template)))
        if record is None:
            if template == DEFAULT_TEMPLATE:
                return _Source(self._default, None)
            raise AppError(*NOT_FOUND)
        data = await self._objects.get(record.object_key)
        if data is None:
            log.warning("docgen.template_object_missing")
            raise AppError(*NOT_FOUND)
        if hashlib.sha256(data).hexdigest() != record.sha256:
            log.warning("docgen.template_digest_mismatch")
            raise AppError(*MISMATCH)
        logo = await self._objects.get(record.logo_key) if record.logo_key else None
        return _Source(data, logo)


def _uuid(value: UUID | str) -> UUID:
    if isinstance(value, UUID):
        return value
    raise AppError(*NOT_FOUND)
