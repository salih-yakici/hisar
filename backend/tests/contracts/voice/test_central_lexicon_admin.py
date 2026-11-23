"""voice `CentralLexiconAdmin`: merkezi sözlük yönetimi (ANAYASA §9 sözleşme testi; DZ3 A1). Gerçek
`CentralLexiconService` iki depoyla aynı testten geçer: sahte `FakeCentralLexiconStore` ve `PgCentralLexiconStore`
(`hisar_ops` rolü, gerçek Postgres; her yazma işlem kaydıyla tek transaction'da). Paylaşılan veritabanında göçün ilk
içeriği de listededir: test yalnızca kendi yazılışlarına bakar ve sonunda onları siler.

Kullanıcı tarafı — ops konsolunun Katalog › Merkezi sözlük ekranı şuna dayanır:
- eklenen kayıt temizlenir (boşluklar), yazanı ve zamanı döner; liste alan, sonra küçük harf yazılışa göre sıralı;
- aynı yazılış (büyük / küçük harf duyarsız kayıtta harf farkı dahil) `central_term_exists` 409; geçersiz kayıt
  `validation_error` 422; üst sınır `lexicon_limit_reached` 409;
- kayıt kendi yazılışını koruyarak güncellenir; olmayan kayıt güncelleme / silmede `not_found` 404;
- her yazma işlem kaydına (eklendi, güncellendi, silindi; yazılış ve kişi) düşer.
"""
from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import text

from hisar_core.errors import AppError
from modules.voice.adapters.pg_central_lexicon import PgCentralLexiconStore
from modules.voice.contract import CentralInput, CentralLexiconAdmin
from modules.voice.services import central_lexicon_service
from modules.voice.services.central_lexicon_service import CentralLexiconService
from tests.contracts.voice.fakes import FakeCentralLexiconStore


@pytest.fixture(params=["sahte", "postgres"])
async def admin(request, ops_engine, owner_engine):
    tag = uuid4().hex[:6].upper()
    terms = [f"ZQ{tag}", f"ZR{tag}", f"zs{tag}"]
    if request.param == "sahte":
        store = FakeCentralLexiconStore([CentralInput("POS", "pos")])

        async def events(ids):
            return [(a, t, by) for a, t, by in store.events if t in terms]
        yield SimpleNamespace(svc=CentralLexiconService(store), terms=terms, events=events)
        return
    ops, owner = ops_engine, owner_engine

    async def events(ids):
        async with ops.connect() as conn:
            rows = await conn.execute(text("SELECT action, term, actor FROM voice_central_lexicon_events "
                                           "WHERE term = ANY(:t) ORDER BY id"), {"t": terms})
            return [tuple(r) for r in rows]
    try:
        yield SimpleNamespace(svc=CentralLexiconService(PgCentralLexiconStore(ops)), terms=terms, events=events)
    finally:
        async with owner.begin() as conn:
            await conn.execute(text("DELETE FROM voice_central_lexicon WHERE term = ANY(:t)"), {"t": terms})
            await conn.execute(text("DELETE FROM voice_central_lexicon_events WHERE term = ANY(:t)"), {"t": terms})


async def _fails(call, expected: tuple[str, int]) -> None:
    with pytest.raises(AppError) as e:
        await call
    assert (e.value.code, e.value.status) == expected


async def test_add_update_delete_with_events(admin):
    s: CentralLexiconAdmin = admin.svc
    zq, zr, zs = admin.terms
    added = await s.add(CentralInput(f"  {zq} ", " z  q ", domain="abbreviation"), "ops:ali")
    assert (added.term, added.reading, added.case_sensitive, added.stem, added.domain, added.updated_by) == (
        zq, "z q", True, False, "abbreviation", "ops:ali") and added.updated_at is not None
    other = await s.add(CentralInput(zs, "z s", case_sensitive=False, domain="unit"), "ops:ali")
    mine = [e for e in await s.list() if e.term in admin.terms]
    assert [(e.id, e.domain) for e in mine] == [(added.id, "abbreviation"), (other.id, "unit")]   # alan, yazılış

    await _fails(s.add(CentralInput(zq, "başka"), "ops:ali"), ("central_term_exists", 409))
    await _fails(s.add(CentralInput(zs.upper(), "x"), "ops:ali"), ("central_term_exists", 409))   # duyarsız kayıt
    await _fails(s.add(CentralInput("-x", "y"), "ops:ali"), ("validation_error", 422))
    await _fails(s.add(CentralInput(zr, "y", domain="spor"), "ops:ali"), ("validation_error", 422))

    kept = await s.update(added.id, CentralInput(zq, "z q", stem=True, domain="abbreviation"), "ops:ayse")
    assert (kept.id, kept.stem, kept.updated_by) == (added.id, True, "ops:ayse")
    renamed = await s.update(added.id, CentralInput(zr, "z r", domain="finance"), "ops:ayse")
    assert (renamed.term, renamed.domain) == (zr, "finance")
    await _fails(s.update(added.id, CentralInput(zs, "x", case_sensitive=False), "ops:ali"),
                 ("central_term_exists", 409))
    await _fails(s.update(uuid4(), CentralInput(f"ZZ{zq}", "x"), "ops:ali"), ("not_found", 404))

    await s.delete(added.id, "ops:ali")
    await _fails(s.delete(added.id, "ops:ali"), ("not_found", 404))
    assert [e.id for e in await s.list() if e.term in admin.terms] == [other.id]
    assert await admin.events(None) == [("added", zq, "ops:ali"), ("added", zs, "ops:ali"),
                                        ("updated", zq, "ops:ayse"), ("updated", zr, "ops:ayse"),
                                        ("removed", zr, "ops:ali")]


async def test_ceiling(admin, monkeypatch):
    s: CentralLexiconAdmin = admin.svc
    monkeypatch.setattr(central_lexicon_service, "CENTRAL_MAX", len(await s.list()))
    await _fails(s.add(CentralInput(admin.terms[0], "z q"), "ops:ali"), ("lexicon_limit_reached", 409))
