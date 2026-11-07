"""voice `Lexicon` (ANAYASA §9 sözleşme testi; SES S3). Aynı testler sahte depoya ve Postgres'e.

Portalın sözlük ekranı şuna dayanır: girdi temizlenir, telaffuzda okunuş zorunlu, tanınacak kelimede okunuş yok; aynı
yazılış (büyük / küçük harf fark etmez) `lexicon_entry_exists`; sınırda `lexicon_limit_reached`; liste yalnızca o
kurumun; başka kurumun kaydı değiştirilemez / silinemez (`not_found`); değişiklik denetime yazılır.
"""
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.voice.adapters.pg_lexicon import PgLexiconStore
from modules.voice.contract import Lexicon, LexiconInput
from modules.voice.services.lexicon_service import LexiconService
from tests.contracts.voice.fakes import FakeLexiconStore


class Limits:
    async def get(self, tenant_id, limit):
        assert limit is Limit.VOICE_LEXICON_ENTRIES_PER_TENANT
        return 5


@pytest.fixture(params=["sahte", "postgres"])
async def lexicon(request, app_engine, tenants):
    a, b = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    if request.param == "sahte":
        yield LexiconService(FakeLexiconStore(), Limits()), a, b, None
        return
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    svc = LexiconService(PgLexiconStore(sessions, PgAuditLog), Limits())
    yield svc, a, b, sessions
    for tenant in (a, b):                    # tohumdaki satır (tests/fixtures/db.py) kalır
        for e in await svc.list(tenant):
            if e.created_by == "test":
                await svc.delete(tenant, e.id, "test")


async def test_cleans_validates_and_isolates(lexicon):
    svc, a, b, _ = lexicon
    s: Lexicon = svc
    added = await s.add(a, LexiconInput("tts", "  Maxi  ", "  mak  si ", note="  kart  "), "test")
    assert (added.term, added.reading, added.note, added.created_by) == ("Maxi", "mak si", "kart", "test")
    stt = await s.add(a, LexiconInput("stt", "KVKK", reading="yok sayılır", case_sensitive=True), "test")
    assert (stt.reading, stt.case_sensitive) == (None, False)                 # tanınacak kelimede okunuş yok
    for bad in (LexiconInput("tts", "Maxi2"), LexiconInput("tts", "   ", "x"), LexiconInput("xx", "a", "b")):
        with pytest.raises(AppError) as e:
            await s.add(a, bad, "test")
        assert e.value.code == "validation_error"
    with pytest.raises(AppError) as e:
        await s.add(a, LexiconInput("tts", "MAXI", "maksi"), "test")         # harf farkı aynı kayıt sayılır
    assert e.value.code == "lexicon_entry_exists"
    assert await s.add(b, LexiconInput("tts", "Maxi", "maksi"), "test")      # başka kurumda serbest
    assert [e.term for e in await s.list(a, "tts")] == ["Maxi"]
    assert {e.term for e in await s.list(a, "stt") if e.created_by == "test"} == {"KVKK"}
    for call in (s.update(b, added.id, LexiconInput("tts", "Maxi", "x"), "test"), s.delete(b, added.id, "test")):
        with pytest.raises(AppError) as e:
            await call
        assert e.value.code == "not_found"
    updated = await s.update(a, added.id, LexiconInput("tts", "Maxi", "maksi", case_sensitive=True), "test")
    assert (updated.reading, updated.case_sensitive) == ("maksi", True)


async def test_limit_and_audit(lexicon):
    svc, a, _, sessions = lexicon
    for term in ("Bir", "İki", "Üç", "Dört", "Beş"):
        if len(await svc.list(a)) < 5:           # Postgres'te tohum satırı da sayılır
            await svc.add(a, LexiconInput("stt", term), "test")
    with pytest.raises(AppError) as e:
        await svc.add(a, LexiconInput("stt", "Altı"), "test")
    assert e.value.code == "lexicon_limit_reached"
    if sessions is None:
        return
    from hisar_core.db import tenant_session
    async with tenant_session(sessions, a) as s:
        actions = (await s.execute(text("SELECT action, detail FROM audit_log WHERE tenant_id = :t AND action "
                                        "LIKE 'voice.lexicon%'"), {"t": a})).all()
    assert len(actions) >= 3 and all("term" not in (row.detail or {}) for row in actions)   # yazılış denetime girmez
