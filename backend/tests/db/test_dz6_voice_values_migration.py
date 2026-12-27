"""Göç 0110 / 0112 (SON V3–V4, DZ6): voice değerleri İngilizce. 0110 eski değerli satırları yeni değere çevirir (duygu,
tını, kontrol sonucu, ses kimliği) ve CHECK iki kümeyi de kabul eder; 0112 CHECK'i yeni kümeye daraltır (eski değer
eklenemez); downgrade iki adımda geri döner. Yeni değerler sözleşmenin enum üyelerinden, eski Türkçe değerler
sözleşmede artık yok (burada eşlemenin sol tarafı); test sonunda şema yine head'de, satırlar silinir."""
import json
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.voice.contract import CHECK_RESULTS, SENTIMENTS, VOICE_GENDERS, CheckResult, Sentiment, VoiceGender
from tests.fixtures.db import _alembic, restore_head

NARROW = "0112"
# Eski Türkçe değer → sözleşmenin yeni üyesi
OLD_SENTIMENTS = {"olumlu": Sentiment.POSITIVE, "notr": Sentiment.NEUTRAL, "olumsuz": Sentiment.NEGATIVE}
OLD_GENDERS = {"kadin": VoiceGender.FEMALE, "erkek": VoiceGender.MALE}
OLD_RESULTS = {"uydu": CheckResult.MET, "uymadi": CheckResult.NOT_MET, "gecersiz": CheckResult.NOT_APPLICABLE}


async def _run(engine, tenant, sql: str, **params):
    async with tenant_session(async_sessionmaker(engine), tenant) as s:
        result = await s.execute(text(sql), {"t": tenant, **params})
        return result.all() if result.returns_rows else []


async def _seed(engine, tenant, tag: str) -> dict[str, list[uuid.UUID]]:
    """0109'daki şemaya eski değerli satırlar: her duygu bir görüşme ve bir toplu iş kaydı, her tını bir ses, kontrol
    listesinde her sonuç (sırası ve kanıtı korunmalı), eski ve öteki ses kimliğiyle iki seslendirme."""
    ids: dict[str, list[uuid.UUID]] = {"calls": [], "items": [], "profiles": [], "syntheses": []}
    batch = uuid.uuid4()
    await _run(engine, tenant, "INSERT INTO voice_batches (tenant_id, id, name, channel, created_by) "
                               "VALUES (:t, :b, :n, 'api', 'test')", b=batch, n=f"dz6-{tag}")
    for i, old in enumerate(OLD_SENTIMENTS):
        call, item = uuid.uuid4(), uuid.uuid4()
        checklist = [{"item": f"M{n}", "result": str(r), "evidence": f"kanıt {n}", "turn": n}
                     for n, r in enumerate(OLD_RESULTS)] + [{"item": "Sonuçsuz"}]
        await _run(engine, tenant, """INSERT INTO voice_calls (tenant_id, id, assistant, actor, duration_s, turns,
                   end_reason, sentiment, checklist) VALUES (:t, :id, :a, 'test', 1, 1, 'silence', :s,
                   CAST(:c AS jsonb))""", id=call, a=f"dz6-{tag}", s=str(old), c=json.dumps(checklist))
        await _run(engine, tenant, """INSERT INTO voice_batch_items (tenant_id, id, batch_id, position, filename,
                   content_type, size, sentiment) VALUES (:t, :id, :b, :p, 'a.wav', 'audio/wav', 1, :s)""",
                   id=item, b=batch, p=i, s=str(old))
        ids["calls"].append(call)
        ids["items"].append(item)
    for old in OLD_GENDERS:
        profile = uuid.uuid4()
        await _run(engine, tenant, """INSERT INTO voice_profiles (tenant_id, id, name, owner_name, requested_by, kind,
                   gender) VALUES (:t, :id, :n, 'Hisar', 'test', 'designed', :g)""",
                   id=profile, n=f"dz6-{tag}-{old}", g=str(old))
        ids["profiles"].append(profile)
    for voice in ("varsayilan", "zeynep"):
        synthesis = uuid.uuid4()
        await _run(engine, tenant, """INSERT INTO voice_syntheses (tenant_id, id, voice, voice_name, channel, actor,
                   chars, duration_ms) VALUES (:t, :id, :v, 'Ses', 'api', 'test', 1, 1)""", id=synthesis, v=voice)
        ids["syntheses"].append(synthesis)
    return ids


async def _values(engine, tenant, ids) -> dict[str, list]:
    async def col(table: str, column: str, key: str) -> list:
        rows = await _run(engine, tenant, f"SELECT id, {column} FROM {table} WHERE tenant_id = :t AND id = ANY(:ids)",
                          ids=ids[key])
        by_id = dict(rows)
        return [by_id[i] for i in ids[key]]
    return {"call_sentiment": await col("voice_calls", "sentiment", "calls"),
            "item_sentiment": await col("voice_batch_items", "sentiment", "items"),
            "gender": await col("voice_profiles", "gender", "profiles"),
            "checklist": await col("voice_calls", "checklist", "calls"),
            "voice": await col("voice_syntheses", "voice", "syntheses")}


def _results(checklist: list[dict]) -> list:
    return [c.get("result") for c in checklist]


async def _insert_call(engine, tenant, sentiment: str) -> None:
    await _run(engine, tenant, """INSERT INTO voice_calls (tenant_id, assistant, actor, duration_s, turns, end_reason,
               sentiment) VALUES (:t, 'dz6-probe', 'test', 1, 1, 'silence', :s)""", s=sentiment)


async def _cleanup(engine, tenant) -> None:
    for sql in ("DELETE FROM voice_calls WHERE tenant_id = :t AND assistant LIKE 'dz6-%'",
                "DELETE FROM voice_batches WHERE tenant_id = :t AND name LIKE 'dz6-%'",
                "DELETE FROM voice_batch_items WHERE tenant_id = :t AND batch_id NOT IN "
                "(SELECT id FROM voice_batches WHERE tenant_id = :t)",
                "DELETE FROM voice_profiles WHERE tenant_id = :t AND name LIKE 'dz6-%'",
                "DELETE FROM voice_syntheses WHERE tenant_id = :t AND voice_name = 'Ses' AND actor = 'test'"):
        async with tenant_session(async_sessionmaker(engine), tenant) as s:
            await s.execute(text(sql), {"t": tenant})


async def test_values_translated_widened_and_downgraded(migrated, owner_engine, tenants):
    tenant, other = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    await owner_engine.dispose()                         # havuzdaki bağlantı ALTER TABLE kilidini bekletmesin
    try:
        _alembic(migrated, "downgrade", "0109")
        mine, theirs = await _seed(owner_engine, tenant, "a"), await _seed(owner_engine, other, "b")
        await owner_engine.dispose()

        _alembic(migrated, "upgrade", "0110")                                  # genişlet + dönüştür
        for t, ids in ((tenant, mine), (other, theirs)):                       # bütün kurumlarda (RLS + FORCE)
            v = await _values(owner_engine, t, ids)
            assert v["call_sentiment"] == v["item_sentiment"] == list(OLD_SENTIMENTS.values())
            assert set(v["call_sentiment"]) == set(SENTIMENTS)
            assert v["gender"] == list(OLD_GENDERS.values()) and set(v["gender"]) == set(VOICE_GENDERS)
            for checklist in v["checklist"]:
                assert _results(checklist) == [*OLD_RESULTS.values(), None]    # sıra aynı, sonuçsuz madde aynen
                assert set(_results(checklist)[:-1]) == set(CHECK_RESULTS)
                assert [(c["item"], c.get("evidence"), c.get("turn")) for c in checklist[:-1]] == [
                    (f"M{n}", f"kanıt {n}", n) for n in range(len(OLD_RESULTS))]
            assert v["voice"] == ["default", "zeynep"]                         # öteki kimlik aynen
        await _insert_call(owner_engine, tenant, "olumlu")                     # geniş CHECK eskiyi de kabul eder
        await _insert_call(owner_engine, tenant, str(Sentiment.POSITIVE))
        with pytest.raises(DBAPIError):
            await _insert_call(owner_engine, tenant, "harika")
        await _run(owner_engine, tenant, "DELETE FROM voice_calls WHERE tenant_id = :t AND assistant = 'dz6-probe'")
        await owner_engine.dispose()

        _alembic(migrated, "upgrade", NARROW)                                  # daralt: eski değer eklenemez
        assert (await _values(owner_engine, tenant, mine))["call_sentiment"] == list(OLD_SENTIMENTS.values())
        with pytest.raises(DBAPIError):
            await _insert_call(owner_engine, tenant, "olumlu")
        with pytest.raises(DBAPIError):
            await _run(owner_engine, tenant, """INSERT INTO voice_profiles (tenant_id, name, owner_name, requested_by,
                       kind, gender) VALUES (:t, 'dz6-probe', 'Hisar', 'test', 'designed', 'kadin')""")
        await _insert_call(owner_engine, tenant, str(Sentiment.NEUTRAL))
        await owner_engine.dispose()

        _alembic(migrated, "downgrade", "0111")                                # 1. adım: yalnızca CHECK genişler
        await _insert_call(owner_engine, tenant, "notr")
        await _run(owner_engine, tenant, "DELETE FROM voice_calls WHERE tenant_id = :t AND assistant = 'dz6-probe'")
        await owner_engine.dispose()

        _alembic(migrated, "downgrade", "0109")                                # 2. adım: veri geri, CHECK eski
        v = await _values(owner_engine, tenant, mine)
        assert v["call_sentiment"] == v["item_sentiment"] == [str(s) for s in OLD_SENTIMENTS]
        assert v["gender"] == [str(g) for g in OLD_GENDERS]
        assert all(_results(c) == [*map(str, OLD_RESULTS), None] for c in v["checklist"])
        assert v["voice"] == ["varsayilan", "zeynep"]
        with pytest.raises(DBAPIError):
            await _insert_call(owner_engine, tenant, str(Sentiment.POSITIVE))
        await owner_engine.dispose()
    finally:
        await restore_head(migrated, async_sessionmaker(owner_engine), tenants)
        await _cleanup(owner_engine, tenant)
        await _cleanup(owner_engine, other)
