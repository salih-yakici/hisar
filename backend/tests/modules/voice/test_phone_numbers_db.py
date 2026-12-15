"""Göç 0119 (TEL, ADR-106): voice'un yazma fonksiyonu asistan denetimi, numara, işlem kaydı ve kurumun denetim
kaydını tek işlemde yazar (son adım hata verirse hiçbiri kalmaz); numara biçimi veritabanında da CHECK; gösterge
fonksiyonu kurumu yalnızca oturum bağlamından okur (bağlamsız boş); arşivli asistana atama kabul edilir (bilerek,
"var mı"; telefonda karşılanmaması bilet yolunun işi, adım 7); `voice_calls.channel` varsayılanı `browser`.
EXECUTE kapsamı ve doğrudan yazma yasağı adım 4'ün `test_rls.py` testlerinde."""
from __future__ import annotations

import random
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from modules.voice.adapters.pg_calls import PgCallLog
from modules.voice.adapters.pg_phone import PgPhoneNumberStore
from modules.voice.contract import CallChannel
from modules.voice.domain.calls import CallSummary

_ASSIGN = text("SELECT voice_phone_assign(:n, :t, :a, :by)")


def _number() -> str:
    return f"8{random.randint(10_000_000, 99_999_999)}"


def _sqlstate(e: DBAPIError) -> str | None:
    return getattr(e.orig, "sqlstate", None)


async def _cleanup(owner_engine, *numbers: str) -> None:
    async with owner_engine.begin() as conn:
        await conn.execute(text("DELETE FROM voice_phone_numbers WHERE number = ANY(:n)"), {"n": list(numbers)})


async def test_failing_last_step_writes_nothing(ops_engine, owner_engine, tenants):
    acme = tenants["acme"]["tenant"]
    number, actor = _number(), "   "                  # yalnızca boşluk: tablolar kabul eder, audit_append_ops reddeder
    try:
        with pytest.raises(DBAPIError) as e:
            async with ops_engine.begin() as conn:
                await conn.execute(_ASSIGN, {"n": number, "t": acme, "a": tenants["acme"]["assistant"], "by": actor})
        assert _sqlstate(e.value) == "22023"
        async with owner_engine.connect() as conn:
            assert (await conn.execute(text("SELECT count(*) FROM voice_phone_numbers WHERE number = :n"),
                                       {"n": number})).scalar_one() == 0
        async with tenant_session(async_sessionmaker(owner_engine), acme) as s:
            assert (await s.execute(text("SELECT count(*) FROM audit_log WHERE action LIKE 'voice.phone_%' "
                                         "AND detail->>'by' = :by"), {"by": actor})).scalar_one() == 0
    finally:
        await _cleanup(owner_engine, number)


@pytest.mark.parametrize("bad", ["0123", "12", "1" * 16, "12a", "+905321234567"])
async def test_number_check_holds_in_the_database(owner_engine, tenants, bad):
    with pytest.raises(DBAPIError) as e:
        async with owner_engine.begin() as conn:
            await conn.execute(text("INSERT INTO voice_phone_numbers (number, tenant_id, assistant_id, created_by) "
                                    "VALUES (:n, :t, :a, 'ops:x')"),
                               {"n": bad, "t": tenants["acme"]["tenant"], "a": tenants["acme"]["assistant"]})
    assert _sqlstate(e.value) == "23514"


async def test_assistant_refs_reads_only_the_session_tenant(ops_engine, app_engine, owner_engine, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    number = _number()
    sessions = async_sessionmaker(app_engine)
    try:
        await PgPhoneNumberStore(ops_engine).assign("ops:ali", number, acme["tenant"], acme["assistant"])
        async with sessions() as s:                                                    # bağlamsız: boş
            assert (await s.execute(text("SELECT count(*) FROM voice_phone_assistant_refs()"))).scalar_one() == 0
        async with tenant_session(sessions, globex["tenant"]) as s:
            refs = set((await s.execute(text("SELECT voice_phone_assistant_refs()"))).scalars())
        assert acme["assistant"] not in refs
        async with tenant_session(sessions, acme["tenant"]) as s:
            refs = set((await s.execute(text("SELECT voice_phone_assistant_refs()"))).scalars())
        assert acme["assistant"] in refs
    finally:
        await _cleanup(owner_engine, number)


async def test_archived_assistant_can_be_assigned(ops_engine, owner_engine, tenants):
    acme = tenants["acme"]["tenant"]
    aid, number = uuid.uuid4(), _number()
    sessions = async_sessionmaker(owner_engine)
    async with tenant_session(sessions, acme) as s:
        await s.execute(text("INSERT INTO assistants (id, tenant_id, slug, name, definition, archived_at, archived_by) "
                             "VALUES (:id, :t, :slug, 'Arşiv', '{}'::jsonb, now(), 'u')"),
                        {"id": aid, "t": acme, "slug": f"tel-arsiv-{aid.hex[:8]}"})
    try:
        row = await PgPhoneNumberStore(ops_engine).assign("ops:ali", number, acme, aid)
        assert (row.assistant_id, row.enabled) == (aid, True)
    finally:
        await _cleanup(owner_engine, number)
        async with tenant_session(sessions, acme) as s:
            await s.execute(text("DELETE FROM assistants WHERE tenant_id = :t AND id = :a"), {"t": acme, "a": aid})


async def test_call_channel_defaults_to_browser_and_is_checked(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine)
    actor = f"kanal-{uuid.uuid4().hex[:6]}"
    insert = ("INSERT INTO voice_calls (tenant_id, assistant, actor, duration_s, turns, end_reason{col}) "
              "VALUES (:t, 'destek', :u, 1, 0, 'silence'{val})")
    try:
        async with tenant_session(sessions, acme) as s:
            await s.execute(text(insert.format(col="", val="")), {"t": acme, "u": actor})
            assert (await s.execute(text("SELECT channel FROM voice_calls WHERE actor = :u"),
                                    {"u": actor})).scalar_one() == "browser"
        phone = await PgCallLog(sessions).record(acme, actor, CallSummary(
            "destek", 3.0, 1, (None, None), (None, None), (None, None), "client_left", (),
            channel=CallChannel.PHONE))
        async with tenant_session(sessions, acme) as s:
            assert (await s.execute(text("SELECT channel FROM voice_calls WHERE id = :c"),
                                    {"c": phone})).scalar_one() == "phone"
        with pytest.raises(DBAPIError):
            async with tenant_session(sessions, acme) as s:
                await s.execute(text(insert.format(col=", channel", val=", 'sip'")), {"t": acme, "u": actor})
    finally:
        async with tenant_session(sessions, acme) as s:
            await s.execute(text("DELETE FROM voice_calls WHERE actor = :u"), {"u": actor})
