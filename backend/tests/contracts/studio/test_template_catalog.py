"""studio sözleşmesi: şablon kataloğu yönetimi `TemplateCatalogAdmin` (SK, ADR-080; ANAYASA §9 sözleşme testi;
DZ3 A1). Gerçek servis (`TemplateCatalogService`) sahte depoyla (`FakeTemplateCatalogStore`) ve Postgres deposuyla
(`PgTemplateCatalogStore`, `hisar_ops`) aynı testten geçer.

Kullanıcı tarafı — ops konsolu şuna dayanır:
- liste: konsol şablonları önce (kısa ada göre), yerleşikler salt okunur (`source="builtin"`);
- taslak yerleşik kurallardan geçer: yerleşik kısa ad `template_slug_taken` (409), `verified` / kural dışı alan
  422; sürüm alanı yok sayılır (sürümü yayım verir);
- yayım yeni ve değişmez sürüm (1, 2, ...), değişmemiş taslak `template_unchanged` (409); hedef `all` (kurum yok)
  ya da `selected` (en az bir, var olan kurum; yoksa `template_audience_invalid` 422); hedef kurumlar kısa adlarıyla
  sıralı döner;
- hedef değiştirme ve geri çekme yalnızca yayındakinde (`template_not_published` 409); bilinmeyen şablon
  `template_not_found` (404);
- işlem kaydı yeni önce: eylem, sürüm, hedef türü, kurum sayısı, gerekçe (içerik yok).
"""
from uuid import uuid4

import pytest
from sqlalchemy import text

from hisar_core.errors import AppError
from modules.studio.adapters.pg_catalog_store import PgTemplateCatalogStore
from modules.studio.contract import TemplateCatalogAdmin
from modules.studio.domain.template_rules import parse_template
from modules.studio.services.template_catalog import TemplateCatalogService
from tests.contracts.studio.fakes import FakeTemplateCatalogStore

RAW = {"name": "Satın alma", "description": "Tedarikçi teklifleri", "model": "strong", "tools": ["search_documents"],
       "system_prompt": "Kısa cevap ver.", "category": "Finans"}
BUILTIN = {"general-document": parse_template({**RAW, "slug": "general-document"}, max_tools=6, known_skills=set())}
OPS = "ops:ali@hisar.test"


@pytest.fixture(params=["sahte", "postgres"])
async def catalog(request, ops_engine, owner_engine, tenants):
    ids = {"acme": tenants["acme"]["tenant"], "globex": tenants["globex"]["tenant"]}
    slugs: list[str] = []

    async def directory():
        return dict(ids)

    store = FakeTemplateCatalogStore(ids) if request.param == "sahte" else PgTemplateCatalogStore(ops_engine)
    yield TemplateCatalogService(store, BUILTIN, frozenset(), 6, directory), ids, slugs
    if request.param == "postgres" and slugs:
        async with owner_engine.begin() as conn:
            await conn.execute(text("DELETE FROM catalog_templates WHERE slug = ANY(:s)"), {"s": slugs})


def _code(e: pytest.ExceptionInfo) -> tuple[str, int]:
    return e.value.code, e.value.status


async def test_draft_publish_audience_withdraw(catalog):
    svc, ids, slugs = catalog
    admin: TemplateCatalogAdmin = svc
    slug = f"soz-{uuid4().hex[:8]}"
    slugs.append(slug)
    d = await admin.save_draft(OPS, {**RAW, "slug": slug, "version": 9})
    assert (d.entry.slug, d.entry.status, d.entry.latest_version, d.entry.created_by) == (slug, "draft", None, OPS)
    assert "version" not in d.entry.draft and d.template.name == "Satın alma" and d.unpublished_changes
    rows = await admin.list()
    mine = next(r for r in rows if r.slug == slug)
    assert (mine.source, mine.status, mine.latest_version, mine.category) == ("console", "draft", None, "Finans")
    builtin = next(r for r in rows if r.slug == "general-document")
    assert builtin.source == "builtin" and rows.index(mine) < rows.index(builtin)        # konsol şablonları önce

    d = await admin.publish(OPS, slug, "selected", [" globex ", "acme", "acme"])
    assert (d.entry.status, d.entry.latest_version, d.unpublished_changes) == ("published", 1, False)
    assert d.audience_slugs == ("acme", "globex") and d.entry.audience_tenants == tuple(sorted(ids.values()))
    assert d.entry.latest_document["version"] == 1 and [v.version for v in d.entry.versions] == [1]
    with pytest.raises(AppError) as e:
        await admin.publish(OPS, slug, "all", [])
    assert _code(e) == ("template_unchanged", 409)

    d = await admin.set_audience(OPS, slug, "all", [])
    assert (d.entry.audience, d.entry.audience_tenants, d.audience_slugs) == ("all", (), ())
    for audience, tenants in (("selected", []), ("selected", ["olmayan-kurum"]), ("all", ["acme"])):
        with pytest.raises(AppError) as e:
            await admin.set_audience(OPS, slug, audience, tenants)
        assert _code(e) == ("template_audience_invalid", 422)

    d = await admin.save_draft(OPS, {**RAW, "slug": slug, "system_prompt": "Tablo ver."})
    assert d.unpublished_changes and d.entry.latest_version == 1
    d = await admin.publish(OPS, slug, "selected", ["acme"])
    assert (d.entry.latest_version, d.audience_slugs) == (2, ("acme",))
    assert [v.version for v in d.entry.versions] == [2, 1] and d.entry.latest_document["system_prompt"] == "Tablo ver."

    d = await admin.withdraw(OPS, slug, "  Yanlış kategori ")
    assert d.entry.status == "withdrawn"
    events = [(e.action, e.version, e.audience, e.tenants) for e in d.entry.events]
    assert events == [("withdrawn", 2, None, None), ("published", 2, "selected", 1), ("draft_saved", None, None, None),
                      ("audience_changed", 1, "all", 0), ("published", 1, "selected", 2),
                      ("draft_saved", None, None, None)]
    assert d.entry.events[0].reason == "Yanlış kategori" and all(e.actor == OPS for e in d.entry.events)
    for call in (admin.withdraw(OPS, slug, "x"), admin.set_audience(OPS, slug, "all", [])):
        with pytest.raises(AppError) as e:
            await call
        assert _code(e) == ("template_not_published", 409)
    assert (await admin.get(slug)).entry.status == "withdrawn"


async def test_rules_and_unknown(catalog):
    svc, _ids, _slugs = catalog
    for raw, code in (({**RAW, "slug": "general-document"}, ("template_slug_taken", 409)),
                      ({**RAW, "slug": f"soz-{uuid4().hex[:8]}", "verified": True}, ("template_invalid", 422)),
                      ({**RAW, "slug": f"soz-{uuid4().hex[:8]}", "tools": ["olmayan_arac"]}, None)):
        with pytest.raises(AppError) as e:
            await svc.save_draft(OPS, raw)
        assert e.value.status == 422 if code is None else _code(e) == code
    for call in (svc.get("olmayan-sablon"), svc.publish(OPS, "olmayan-sablon", "all", []),
                 svc.set_audience(OPS, "olmayan-sablon", "all", []), svc.withdraw(OPS, "olmayan-sablon", "x")):
        with pytest.raises(AppError) as e:
            await call
        assert _code(e) == ("template_not_found", 404)
