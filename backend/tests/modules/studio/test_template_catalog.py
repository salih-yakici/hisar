"""Şablon kataloğu yönetimi (SK adım 3): taslak ve yayım aynı kurallardan; yerleşik kısa ad, verified, hedef
denetimi; yayım yeni sürüm (değişmez), değişmemiş taslak yeniden yayımlanmaz; her yazma işlem kaydına."""
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from modules.studio.contract import CatalogEntry, CatalogVersion
from modules.studio.domain.template_rules import parse_template
from modules.studio.services.template_catalog import TemplateCatalogService

RAW = {"slug": "satin-alma", "name": "Satın alma", "description": "Tedarikçi teklifleri", "model": "strong",
       "tools": ["search_documents"], "system_prompt": "Kısa cevap ver.", "category": "Finans"}
BUILTIN = {"general-document": parse_template({**RAW, "slug": "general-document"}, max_tools=6, known_skills=set())}


class Store:
    def __init__(self) -> None:
        self.entries_: dict[str, CatalogEntry] = {}
        self.documents: dict[tuple[str, int], dict] = {}
        self.events: list = []
        self.tenants = {"acme": uuid4(), "globex": uuid4()}
        self.used = {"general-document": (2, 5)}

    async def entries(self):
        return list(self.entries_.values())

    async def get(self, slug):
        e = self.entries_.get(slug)
        if e is None:
            return None
        return replace(e, latest_document=self.documents.get((slug, e.latest_version or 0)),
                       events=tuple(ev for s, ev in reversed(self.events) if s == slug))   # yeni önce

    async def usage(self):
        return self.used

    async def tenant_map(self):
        return dict(self.tenants)

    async def save_draft(self, slug, draft, event):
        now = datetime.now(UTC)
        old = self.entries_.get(slug)
        self.entries_[slug] = replace(old, draft=draft, updated_at=now) if old else CatalogEntry(
            slug, "draft", "all", draft, None, (), event.actor, now)
        self.events.append((slug, event))

    async def publish(self, slug, version, document, audience, tenants, event):
        self.documents[(slug, version)] = document
        e = self.entries_[slug]
        self.entries_[slug] = replace(e, status="published", latest_version=version, audience=audience,
                                      audience_tenants=tuple(tenants),
                                      versions=(CatalogVersion(version, event.actor, event.at), *e.versions))
        self.events.append((slug, event))

    async def set_audience(self, slug, audience, tenants, event):
        self.entries_[slug] = replace(self.entries_[slug], audience=audience, audience_tenants=tuple(tenants))
        self.events.append((slug, event))

    async def withdraw(self, slug, event):
        self.entries_[slug] = replace(self.entries_[slug], status="withdrawn")
        self.events.append((slug, event))


def _svc(store=None) -> TemplateCatalogService:
    store = store or Store()
    return TemplateCatalogService(store, BUILTIN, frozenset(), 6, store.tenant_map)


async def test_draft_publish_versions_audience_withdraw_with_events():
    store = Store()
    svc = _svc(store)
    d = await svc.save_draft("ops:a@hisar.test", {**RAW, "version": 9})
    assert d.entry.status == "draft" and "version" not in d.entry.draft and d.template.name == "Satın alma"
    d = await svc.publish("ops:a@hisar.test", "satin-alma", "selected", ["acme"])
    assert (d.entry.latest_version, d.audience_slugs, d.unpublished_changes) == (1, ("acme",), False)
    assert store.documents[("satin-alma", 1)]["version"] == 1
    with pytest.raises(AppError) as exc:                              # değişmeyen taslak yeni sürüm açmaz
        await svc.publish("ops:a@hisar.test", "satin-alma", "all", [])
    assert exc.value.code == "template_unchanged"
    await svc.save_draft("ops:b@hisar.test", {**RAW, "system_prompt": "Tablo ver."})
    assert (await svc.get("satin-alma")).unpublished_changes is True
    d = await svc.publish("ops:b@hisar.test", "satin-alma", "all", [])
    assert d.entry.latest_version == 2 and store.documents[("satin-alma", 1)]["system_prompt"] == "Kısa cevap ver."
    d = await svc.set_audience("ops:b@hisar.test", "satin-alma", "selected", ["globex", "acme"])
    assert d.audience_slugs == ("acme", "globex")
    d = await svc.withdraw("ops:b@hisar.test", "satin-alma", "Yanlış kategori")
    assert d.entry.status == "withdrawn"
    actions = [(e.action, e.version, e.tenants) for _, e in store.events]
    assert actions == [("draft_saved", None, None), ("published", 1, 1), ("draft_saved", None, None),
                       ("published", 2, 0), ("audience_changed", 2, 2), ("withdrawn", 2, None)]
    assert store.events[-1][1].reason == "Yanlış kategori"


@pytest.mark.parametrize("raw,code", [
    ({**RAW, "slug": "general-document"}, "template_slug_taken"),
    ({**RAW, "verified": True}, "template_invalid"),
    ({**RAW, "tools": ["rm"]}, "template_invalid"),
    ({**RAW, "slug": "X"}, "template_invalid"),
])
async def test_draft_rules(raw, code):
    with pytest.raises(AppError) as exc:
        await _svc().save_draft("ops:a", raw)
    assert exc.value.code == code
    if code == "template_invalid":                                    # konsol nedeni gösterir
        assert exc.value.details == [{"field": "reason", "issue": exc.value.message}]


@pytest.mark.parametrize("audience,tenants,message", [
    ("all", ["acme"], "Herkese"), ("selected", [], "en az bir"), ("selected", ["yok"], "yok"),
])
async def test_audience_rules(audience, tenants, message):
    svc = _svc()
    await svc.save_draft("ops:a", RAW)
    with pytest.raises(AppError) as exc:
        await svc.publish("ops:a", "satin-alma", audience, tenants)
    assert exc.value.code == "template_audience_invalid" and message in exc.value.message


async def test_withdraw_and_audience_need_published_and_list_counts_only():
    store = Store()
    svc = _svc(store)
    await svc.save_draft("ops:a", RAW)
    for call in (svc.withdraw("ops:a", "satin-alma", "neden"), svc.set_audience("ops:a", "satin-alma", "all", [])):
        with pytest.raises(AppError) as exc:
            await call
        assert exc.value.code == "template_not_published"
    with pytest.raises(AppError) as exc:
        await svc.get("yok")
    assert exc.value.code == "template_not_found"
    rows = {r.slug: r for r in await svc.list()}
    assert rows["satin-alma"].source == "console" and rows["satin-alma"].status == "draft"
    assert (rows["general-document"].source, rows["general-document"].tenants, rows["general-document"].assistants) == \
        ("builtin", 2, 5)


async def test_stored_draft_breaking_new_rules_opens_with_problem():
    store = Store()
    svc = _svc(store)
    await svc.save_draft("ops:a", RAW)
    store.entries_["satin-alma"] = replace(store.entries_["satin-alma"], draft={**RAW, "tools": ["eski_arac"]})
    d = await svc.get("satin-alma")
    assert d.template is None and "eski_arac" in (d.problem or "")
    with pytest.raises(AppError) as exc:
        await svc.publish("ops:a", "satin-alma", "all", [])
    assert exc.value.code == "template_invalid"
