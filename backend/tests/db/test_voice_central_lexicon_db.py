"""Merkezi sözlük şeması (göç 0094, ADR-088 ek): yalnızca operatör yazar (işlem kaydıyla), uygulama rolü okur, hata
ayıklama rolü görmez; işlem kaydı yalnızca eklenir; seslendirme önbellekten okur."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.errors import AppError
from modules.voice.adapters.pg_central_lexicon import PgCachedCentralLexicon, PgCentralLexiconStore
from modules.voice.contract import CentralInput


async def _cleanup(owner_engine, *terms: str) -> None:
    async with owner_engine.begin() as conn:
        await conn.execute(text("DELETE FROM voice_central_lexicon WHERE term = ANY(:t)"), {"t": list(terms)})
        await conn.execute(text("DELETE FROM voice_central_lexicon_events WHERE term = ANY(:t)"), {"t": list(terms)})


async def test_ops_writes_with_events_app_reads_debug_role_blind(ops_engine, app_engine, ro_engine, owner_engine):
    term, renamed = f"ZQ{uuid.uuid4().hex[:6].upper()}", f"ZR{uuid.uuid4().hex[:6].upper()}"
    store = PgCentralLexiconStore(ops_engine)
    try:
        added = await store.add(CentralInput(term, "z q", domain="abbreviation"), "ops:ali")
        with pytest.raises(AppError) as e:                                   # tam yazılış veritabanında tekil
            await store.add(CentralInput(term, "başka"), "ops:ali")
        assert e.value.code == "central_term_exists"
        updated = await store.update(added.id, CentralInput(renamed, "z r", stem=True, domain="finance"), "ops:ayse")
        assert (updated.term, updated.stem, updated.domain, updated.updated_by) == (renamed, True, "finance",
                                                                                     "ops:ayse")
        assert any(x.id == added.id for x in await store.list())
        await store.delete(added.id, "ops:ali")
        with pytest.raises(AppError) as e:
            await store.delete(added.id, "ops:ali")
        assert e.value.code == "not_found"
        async with ops_engine.connect() as conn:
            events = (await conn.execute(text("""SELECT action, actor FROM voice_central_lexicon_events
                                                  WHERE entry_id = :i ORDER BY id"""), {"i": added.id})).all()
        assert [tuple(x) for x in events] == [("added", "ops:ali"), ("updated", "ops:ayse"), ("removed", "ops:ali")]
        for sql in ("INSERT INTO voice_central_lexicon (term, reading, domain, created_by, updated_by) "
                    "VALUES ('saldiri', 'x', 'kelime', 'x', 'x')", "UPDATE voice_central_lexicon SET reading = 'x'",
                    "DELETE FROM voice_central_lexicon", "SELECT 1 FROM voice_central_lexicon_events"):
            with pytest.raises(DBAPIError, match="permission denied"):
                async with app_engine.begin() as conn:
                    await conn.execute(text(sql))
        for sql in ("UPDATE voice_central_lexicon_events SET actor = 'x'", "DELETE FROM voice_central_lexicon_events"):
            with pytest.raises(DBAPIError, match="permission denied"):          # işlem kaydı yalnızca eklenir
                async with ops_engine.begin() as conn:
                    await conn.execute(text(sql))
        for table in ("voice_central_lexicon", "voice_central_lexicon_events"):
            with pytest.raises(DBAPIError, match="permission denied"):
                async with ro_engine.connect() as conn:
                    await conn.execute(text(f"SELECT 1 FROM {table} LIMIT 1"))
    finally:
        await _cleanup(owner_engine, term, renamed)


async def test_speech_reads_through_the_cache_with_the_app_role(ops_engine, app_engine, owner_engine):
    term = f"ZC{uuid.uuid4().hex[:6].upper()}"
    now = [0.0]
    cache = PgCachedCentralLexicon(async_sessionmaker(app_engine), ttl_s=60, clock=lambda: now[0])
    try:
        before = await cache.terms()
        assert any(t.term == "rica" and t.stem for t in before)              # göçün ilk içeriği
        await PgCentralLexiconStore(ops_engine).add(CentralInput(term, "z c"), "ops:ali")
        assert all(t.term != term for t in await cache.terms())              # önbellek süresi dolmadı
        now[0] = 61
        assert any(t.term == term for t in await cache.terms())
    finally:
        await _cleanup(owner_engine, term)
