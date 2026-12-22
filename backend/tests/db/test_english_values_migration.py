"""Göç 0108 / 0109 (DZ5 adım 12a-2): merkezi sözlük alanı ve koruma kuralı türü İngilizce. Eski değerli satır yeni
değere çevrilir, 0109 sonrası eski değer eklenemez, downgrade iki adımda geri döner. Test sonunda şema yine head'de,
kurumun kuralları ilk hâlinde."""
import json
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from tests.fixtures.db import _alembic, restore_head

OLD_RULES = [{"kind": "kelime", "label": "Gizli", "value": "Proje Kartal", "action": "MASK"},
             {"kind": "kalip", "label": "Kod", "value": "PRJ-####", "action": "BLOCK"}]


async def _settings(engine, tenant) -> dict:
    async with tenant_session(async_sessionmaker(engine), tenant) as s:
        return (await s.execute(text("SELECT settings FROM tenant_guardrails WHERE tenant_id = :t"),
                                {"t": tenant})).scalar_one()


async def _set_settings(engine, tenant, settings: dict) -> None:
    async with tenant_session(async_sessionmaker(engine), tenant) as s:
        await s.execute(text("UPDATE tenant_guardrails SET settings = CAST(:s AS jsonb) WHERE tenant_id = :t"),
                        {"t": tenant, "s": json.dumps(settings)})


async def _add(engine, term: str, domain: str) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("INSERT INTO voice_central_lexicon (term, reading, domain, created_by, updated_by) "
                                "VALUES (:t, 'z m', :d, 'test', 'test')"), {"t": term, "d": domain})


async def _domain(engine, term: str) -> str:
    async with engine.connect() as conn:
        return (await conn.execute(text("SELECT domain FROM voice_central_lexicon WHERE term = :t"),
                                   {"t": term})).scalar_one()


async def _remove(engine, *terms: str) -> None:
    async with engine.begin() as conn:
        await conn.execute(text("DELETE FROM voice_central_lexicon WHERE term = ANY(:t)"), {"t": list(terms)})


async def test_values_translated_narrowed_and_downgraded_in_two_steps(migrated, owner_engine, tenants):
    tenant = tenants["acme"]["tenant"]
    term, probe = f"ZM{uuid.uuid4().hex[:6].upper()}", f"ZP{uuid.uuid4().hex[:6].upper()}"
    original = await _settings(owner_engine, tenant)
    await owner_engine.dispose()                         # havuzdaki bağlantı ALTER TABLE kilidini bekletmesin
    try:
        _alembic(migrated, "downgrade", "0107")
        await _set_settings(owner_engine, tenant, {"enabled": True, "custom": OLD_RULES})
        await _add(owner_engine, term, "kisaltma")
        await owner_engine.dispose()

        _alembic(migrated, "upgrade", "0108")                                  # genişlet + dönüştür
        assert await _domain(owner_engine, term) == "abbreviation"
        converted = await _settings(owner_engine, tenant)
        assert [r["kind"] for r in converted["custom"]] == ["keyword", "pattern"]
        assert [{**r, "kind": None} for r in converted["custom"]] == [{**r, "kind": None} for r in OLD_RULES]
        assert converted["enabled"] is True                                    # öteki alanlar aynen
        await _add(owner_engine, probe, "kurum")                               # geniş CHECK eskiyi de kabul eder
        await _remove(owner_engine, probe)
        await owner_engine.dispose()

        _alembic(migrated, "upgrade", "0109")                                  # daralt
        with pytest.raises(DBAPIError):
            await _add(owner_engine, probe, "kelime")
        await owner_engine.dispose()

        _alembic(migrated, "downgrade", "0108")                                # 1. adım: yalnızca CHECK genişler
        assert await _domain(owner_engine, term) == "abbreviation"
        await _add(owner_engine, probe, "kurum")
        await _remove(owner_engine, probe)
        await owner_engine.dispose()

        _alembic(migrated, "downgrade", "0107")                                # 2. adım: veri geri, CHECK eski
        assert await _domain(owner_engine, term) == "kisaltma"
        assert [r["kind"] for r in (await _settings(owner_engine, tenant))["custom"]] == ["kelime", "kalip"]
        with pytest.raises(DBAPIError):
            await _add(owner_engine, probe, "word")
        await owner_engine.dispose()
    finally:
        await restore_head(migrated, async_sessionmaker(owner_engine), tenants)
        await _remove(owner_engine, term, probe)
        await _set_settings(owner_engine, tenant, original)
