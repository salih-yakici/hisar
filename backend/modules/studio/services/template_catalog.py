"""Şablon kataloğu yönetimi (SK adım 3, ADR-080): operatör taslağı kaydeder, yeni sürüm olarak yayımlar, hedefini
değiştirir, geri çeker. Taslak da yayım da yerleşik şablonlarla aynı kurallardan geçer (`parse_template`); kısa ad
yerleşik katalogla çakışamaz. `verified`, değerlendirme ve `listed` (SGT) yalnızca dosya kataloğunda (planın kapsam
dışı maddesi). Her yazma işlem kaydına (kim, şablon, sürüm, hedef türü, kurum sayısı; içerik yok)."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from hisar_core.errors import AppError
from modules.studio.contract import (
    Audience,
    CatalogAction,
    CatalogDetail,
    CatalogEntry,
    CatalogEvent,
    CatalogRow,
    Template,
    stored_retrieval,
)
from modules.studio.domain.template_rules import parse_template
from modules.studio.ports import TemplateCatalogStore

FILE_ONLY = ("verified", "evaluation", "listed")
_FILE_ONLY_ANY_VALUE = frozenset({"listed"})    # `listed: false` de reddedilir (SGT Y3): anahtarın varlığı yeter


class TemplateCatalogService:
    def __init__(self, store: TemplateCatalogStore, builtin: dict[str, Template], skills: frozenset[str],
                 max_tools: int, tenants: Callable[[], Awaitable[dict[str, UUID]]]) -> None:
        """`builtin`: dosya kataloğu; `skills`: katalog skill'leri; `max_tools`: platform araç tavanı (limits.toml);
        `tenants`: kurum kısa adı → kimlik (platform dizini; bağlamada verilir, studio dizin tablosunu okumaz)."""
        self._store, self._builtin, self._skills, self._max_tools = store, builtin, skills, max_tools
        self._tenants = tenants

    async def list(self) -> list[CatalogRow]:
        usage = await self._store.usage()
        rows = [CatalogRow(t.slug, t.name, t.category, "builtin", tenants=usage.get(t.slug, (0, 0))[0],
                           assistants=usage.get(t.slug, (0, 0))[1]) for t in self._builtin.values()]
        for e in await self._store.entries():
            name, category = str(e.draft.get("name", e.slug)), str(e.draft.get("category") or "Genel")
            used = usage.get(e.slug, (0, 0))
            rows.append(CatalogRow(e.slug, name, category, "console", e.status, e.latest_version, e.audience,
                                   len(e.audience_tenants), used[0], used[1], e.updated_at))
        return sorted(rows, key=lambda r: (r.source != "console", r.slug))

    async def get(self, slug: str) -> CatalogDetail:
        return await self._detail(await self._entry(slug))

    async def save_draft(self, actor: str, raw: dict[str, Any]) -> CatalogDetail:
        draft = _current({k: v for k, v in raw.items() if k != "version"})       # sürümü yayım verir
        template = self._parse(draft)
        if template.slug in self._builtin:
            raise AppError("template_slug_taken", 409, "Bu kısa ad yerleşik katalogda var; başka bir kısa ad seç")
        await self._store.save_draft(template.slug, draft, _event("draft_saved", actor))
        return await self.get(template.slug)

    async def publish(self, actor: str, slug: str, audience: Audience, tenants: list[str]) -> CatalogDetail:
        entry = await self._entry(slug)
        self._parse(entry.draft)                                          # kurallar değişmiş olabilir
        if entry.status == "published" and entry.draft == _without_version(entry.latest_document):
            raise AppError("template_unchanged", 409, "Taslak yayındaki sürümle aynı; önce taslağı değiştir")
        ids = await self._audience(audience, tenants)
        version = (entry.latest_version or 0) + 1
        await self._store.publish(slug, version, {**entry.draft, "version": version}, audience, ids,
                                  _event("published", actor, version, audience, len(ids)))
        return await self.get(slug)

    async def set_audience(self, actor: str, slug: str, audience: Audience, tenants: list[str]) -> CatalogDetail:
        entry = await self._entry(slug)
        if entry.status != "published":
            raise AppError("template_not_published", 409, "Hedef yalnızca yayındaki şablonda değişir")
        ids = await self._audience(audience, tenants)
        await self._store.set_audience(slug, audience, ids,
                                       _event("audience_changed", actor, entry.latest_version, audience, len(ids)))
        return await self.get(slug)

    async def withdraw(self, actor: str, slug: str, reason: str) -> CatalogDetail:
        entry = await self._entry(slug)
        if entry.status != "published":
            raise AppError("template_not_published", 409, "Yalnızca yayındaki şablon geri çekilir")
        await self._store.withdraw(slug, _event("withdrawn", actor, entry.latest_version, reason=reason.strip()))
        return await self.get(slug)

    async def _entry(self, slug: str) -> CatalogEntry:
        entry = await self._store.get(slug)
        if entry is None:
            raise AppError("template_not_found", 404, "Şablon bulunamadı")
        latest = entry.latest_document
        return replace(entry, draft=_current(entry.draft), latest_document=_current(latest) if latest else latest)

    async def _detail(self, entry: CatalogEntry) -> CatalogDetail:
        """Kurallar sonradan değiştiyse taslak açılır, sorun gösterilir (yayım reddedilir)."""
        try:
            template, problem = self._parse(entry.draft), None
        except AppError as exc:
            template, problem = None, exc.message
        names = {i: s for s, i in (await self._tenants()).items()} if entry.audience_tenants else {}
        return replace(CatalogDetail(entry, template, entry.draft != _without_version(entry.latest_document), problem),
                       audience_slugs=tuple(sorted(names.get(i, str(i)) for i in entry.audience_tenants)))

    def _parse(self, raw: dict[str, Any]) -> Template:
        found = [k for k in FILE_ONLY if raw.get(k) or (k in _FILE_ONLY_ANY_VALUE and k in raw)]
        if found:
            raise _template_invalid(f"{', '.join(found)} yalnızca dosya kataloğunda (değerlendirme seti git'te)")
        try:
            return parse_template(raw, max_tools=self._max_tools, known_skills=self._skills)
        except AppError as exc:
            raise _template_invalid(exc.message) from None      # parse_template yalnızca template_invalid verir

    async def _audience(self, audience: Audience, tenants: list[str]) -> list[UUID]:
        wanted = sorted({t.strip() for t in tenants if t.strip()})
        if audience == "all":
            if wanted:
                raise _audience_invalid("Herkese yayımda kurum seçilmez")
            return []
        if not wanted:
            raise _audience_invalid("Seçili kurumlara yayım için en az bir kurum seç")
        ids = await self._tenants()
        missing = [s for s in wanted if s not in ids]
        if missing:
            raise _audience_invalid(f"Kurum bulunamadı: {', '.join(missing)}")
        return [ids[s] for s in wanted]


def _current(document: dict[str, Any]) -> dict[str, Any]:
    """Saklı ya da içe aktarılan şablonda kalkan arama kipi bugünkü karşılığıyla (`stored_retrieval`)."""
    if "retrieval_mode" not in document:
        return document
    return {**document, "retrieval_mode": stored_retrieval(document["retrieval_mode"])}


def _without_version(document: dict[str, Any] | None) -> dict[str, Any] | None:
    return None if document is None else {k: v for k, v in document.items() if k != "version"}


def _event(action: CatalogAction, actor: str, version: int | None = None, audience: Audience | None = None,
           tenants: int | None = None, reason: str | None = None) -> CatalogEvent:
    return CatalogEvent(action, actor, datetime.now(UTC), version, audience, tenants, reason)


def _template_invalid(reason: str) -> AppError:
    """Konsol nedeni gösterir (operatörün kendi girdisi; içerik değil): ayrıntıda `reason`."""
    return AppError("template_invalid", 422, reason, [{"field": "reason", "issue": reason}])


def _audience_invalid(reason: str) -> AppError:
    return AppError("template_audience_invalid", 422, reason, [{"field": "reason", "issue": reason}])
