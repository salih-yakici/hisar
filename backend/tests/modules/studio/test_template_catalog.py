"""Şablon kataloğu yönetimi (SK adım 3): taslak ve yayım aynı kurallardan; yerleşik kısa ad, verified, hedef
denetimi; yayım yeni sürüm (değişmez), değişmemiş taslak yeniden yayımlanmaz; her yazma işlem kaydına."""
from dataclasses import replace
from datetime import UTC, datetime

import pytest

from hisar_core.errors import AppError
from modules.studio.contract import CatalogEvent, RetrievalMode
from modules.studio.domain.template_rules import parse_template
from modules.studio.services.template_catalog import TemplateCatalogService
from tests.contracts.studio.fakes import FakeTemplateCatalogStore

RAW = {"slug": "satin-alma", "name": "Satın alma", "description": "Tedarikçi teklifleri", "model": "strong",
       "tools": ["search_documents"], "system_prompt": "Kısa cevap ver.", "category": "Finans"}
BUILTIN = {"general-document": parse_template({**RAW, "slug": "general-document"}, max_tools=6, known_skills=set())}


def _svc(store=None) -> TemplateCatalogService:
    store = store or FakeTemplateCatalogStore()
    return TemplateCatalogService(store, BUILTIN, frozenset(), 6, store.tenant_map)


async def test_draft_publish_versions_audience_withdraw_with_events():
    store = FakeTemplateCatalogStore()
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
    ({**RAW, "listed": False}, "template_invalid"),                   # SGT Y3: yanlış değerli de reddedilir
    ({**RAW, "listed": True}, "template_invalid"),
    ({**RAW, "tools": ["rm"]}, "template_invalid"),
    ({**RAW, "slug": "X"}, "template_invalid"),
])
async def test_draft_rules(raw, code):
    with pytest.raises(AppError) as exc:
        await _svc().save_draft("ops:a", raw)
    assert exc.value.code == code
    if code == "template_invalid":                                    # konsol nedeni gösterir
        assert exc.value.details == [{"field": "reason", "issue": exc.value.message}]


async def test_listed_is_file_only_but_card_text_is_allowed():
    """SGT Y3: `listed` yalnızca dosya kataloğunda (konsolda gizleme aracı Geri çek); kart metni konsolda da serbest."""
    with pytest.raises(AppError) as exc:
        await _svc().save_draft("ops:a", {**RAW, "listed": False})
    assert "listed" in exc.value.message
    d = await _svc().save_draft("ops:a", {**RAW, "how_it_works": [{"text": "Teklifleri okur"}], "data_note": "PDF"})
    assert d.template is not None and d.template.listed is True
    assert (d.template.how_it_works[0].text, d.template.data_note) == ("Teklifleri okur", "PDF")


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
    store = FakeTemplateCatalogStore()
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
    store = FakeTemplateCatalogStore()
    svc = _svc(store)
    await svc.save_draft("ops:a", RAW)
    store.entries_["satin-alma"] = replace(store.entries_["satin-alma"], draft={**RAW, "tools": ["eski_arac"]})
    d = await svc.get("satin-alma")
    assert d.template is None and "eski_arac" in (d.problem or "")
    with pytest.raises(AppError) as exc:
        await svc.publish("ops:a", "satin-alma", "all", [])
    assert exc.value.code == "template_invalid"


async def test_removed_routed_mode_in_stored_and_imported_template_becomes_auto():
    """AHD: eski `routed` şablon dosyada ve saklı kayıtta `auto` okunur; kaydedilen ve yayımlanan değer `auto`. Saklı
    kayıt okunurken "yayımlanmamış değişiklik" doğmaz."""
    store = FakeTemplateCatalogStore()
    svc = _svc(store)
    old = {**RAW, "retrieval_mode": "routed"}
    d = await svc.save_draft("ops:a", old)
    assert d.entry.draft["retrieval_mode"] == "auto" and d.template.definition.retrieval_mode is RetrievalMode.AUTO
    now = datetime.now(UTC)
    await store.save_draft("satin-alma", old, CatalogEvent("draft_saved", "ops:a", now))          # güncelleme öncesi
    await store.publish("satin-alma", 1, {**old, "version": 1}, "all", [], CatalogEvent("published", "ops:a", now))
    d = await svc.get("satin-alma")
    assert (d.entry.draft["retrieval_mode"], d.unpublished_changes, d.problem) == ("auto", False, None)
    await svc.save_draft("ops:a", {**d.entry.draft, "system_prompt": "Tablo ver."})
    await svc.publish("ops:a", "satin-alma", "all", [])
    assert store.documents[("satin-alma", 2)]["retrieval_mode"] == "auto"
