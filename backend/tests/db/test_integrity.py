"""FK'sız bütünlük göstergesi (HS adım 3): yetim bağ sayılır, kendiliğinden silinmez; temiz kiracıda sıfır."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker

from apps.portal_api.views.integrity_service import DanglingReferences
from apps.shared.wiring.transaction import PgTenantScope
from hisar_core.config import get_settings
from hisar_core.db import tenant_session
from hisar_core.limits import load_defaults
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.conversations.adapters.pg_tables import PgConversationsTables
from modules.evaluation.adapters.pg_evals import PgEvalStore
from modules.guard.adapters.pg_tables import PgGuardTables
from modules.harness.adapters.pg_tables import PgHarnessTables
from modules.knowledge.adapters.pg_tables import PgKnowledgeTables
from modules.platform.adapters.pg_approvals import PgApprovals
from modules.platform.adapters.pg_audit import PgAuditLog
from modules.platform.adapters.pg_idempotency import PgIdempotency
from modules.studio.adapters.pg_tables import PgStudioTables
from modules.voice.adapters.pg_phone import PgPhoneDirectory


@pytest.fixture
def integrity(app_engine):
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    scope = PgTenantScope(sessions, load_defaults(get_settings().limits_file), audit=PgAuditLog, approvals=PgApprovals,
                          idempotency=PgIdempotency, harness=PgHarnessTables, knowledge=PgKnowledgeTables, connections=PgConnectionsTables, studio=PgStudioTables, conversations=PgConversationsTables, evals=PgEvalStore,
                          guard=PgGuardTables)
    return DanglingReferences(None, scope, PgPhoneDirectory(sessions)), sessions


async def test_dangling_conversation_is_counted_not_deleted(integrity, tenants):
    checker, sessions = integrity
    globex = tenants["globex"]
    before = await checker.count(globex["tenant"])
    ghost = uuid.uuid4()                                        # silinmiş (hiç olmamış) asistan
    async with tenant_session(sessions, globex["tenant"]) as s:
        conv = (await s.execute(text(
            "INSERT INTO conversations (tenant_id, user_id, target_kind, assistant_id, title) "
            "VALUES (:t, :u, 'assistant', :a, 'yetim') RETURNING id"),
            {"t": globex["tenant"], "u": globex["user"], "a": ghost})).scalar_one()
    counts = await checker.count(globex["tenant"])
    assert counts["conversations.assistant"] == before["conversations.assistant"] + 1
    async with tenant_session(sessions, globex["tenant"]) as s:          # kendiliğinden silinmedi
        assert (await s.execute(text("SELECT count(*) FROM conversations WHERE id = :c"), {"c": conv})).scalar() == 1
        await s.execute(text("DELETE FROM conversations WHERE id = :c"), {"c": conv})
    assert await checker.count(globex["tenant"]) == before


async def test_dangling_evaluation_set_is_counted_not_deleted(integrity, tenants):
    """H19 (göç 0054): değerlendirme → asistan FK'sı yok; tüketici kaçırırsa yetim set görünür olur."""
    checker, sessions = integrity
    globex = tenants["globex"]
    before = await checker.count(globex["tenant"])
    ghost = uuid.uuid4()
    async with tenant_session(sessions, globex["tenant"]) as s:
        await s.execute(text("INSERT INTO eval_cases (tenant_id, assistant_id, position, question, expected) "
                             "VALUES (:t, :a, 0, 'Soru?', 'Cevap')"), {"t": globex["tenant"], "a": ghost})
    counts = await checker.count(globex["tenant"])
    assert counts["evaluation.assistant"] == before["evaluation.assistant"] + 1
    async with tenant_session(sessions, globex["tenant"]) as s:
        await s.execute(text("DELETE FROM eval_cases WHERE tenant_id = :t AND assistant_id = :a"),
                        {"t": globex["tenant"], "a": ghost})
    assert await checker.count(globex["tenant"]) == before


async def test_dangling_guard_profile_is_counted_not_deleted(integrity, tenants):
    """KS: asistan tanımı silinmiş (hiç olmamış) koruma profilini gösterirse yetim sayılır; asistan silinmez."""
    checker, sessions = integrity
    globex = tenants["globex"]
    before = await checker.count(globex["tenant"])
    ghost, aid = uuid.uuid4(), uuid.uuid4()
    async with tenant_session(sessions, globex["tenant"]) as s:
        await s.execute(text("INSERT INTO assistants (id, tenant_id, slug, name, definition) "
                             "VALUES (:a, :t, 'yetim-koruma', 'Yetim koruma', "
                             "jsonb_build_object('guard_profile', CAST(:g AS text)))"),
                        {"a": aid, "t": globex["tenant"], "g": str(ghost)})
    counts = await checker.count(globex["tenant"])
    assert counts["assistants.guard_profile"] == before["assistants.guard_profile"] + 1
    async with tenant_session(sessions, globex["tenant"]) as s:          # kendiliğinden silinmedi
        assert (await s.execute(text("SELECT count(*) FROM assistants WHERE id = :a"), {"a": aid})).scalar() == 1
        await s.execute(text("DELETE FROM assistants WHERE id = :a"), {"a": aid})
    assert await checker.count(globex["tenant"]) == before


async def test_phone_number_of_a_deleted_assistant_is_counted_not_closed(integrity, tenants, owner_engine, ops_engine):
    """TEL (ADR-106): açık numaranın asistanı silinirse yetim sayılır; numara kendiliğinden kapanmaz (abonelik yok,
    operatör kapatır); kapalı numara sayılmaz."""
    checker, sessions = integrity
    globex = tenants["globex"]
    before = await checker.count(globex["tenant"])
    aid, number = uuid.uuid4(), f"6{uuid.uuid4().int % 10**8:08d}"
    async with tenant_session(sessions, globex["tenant"]) as s:
        await s.execute(text("INSERT INTO assistants (id, tenant_id, slug, name, definition) "
                             "VALUES (:a, :t, 'telefon-yetim', 'Telefon', '{}'::jsonb)"), {"a": aid, "t": globex["tenant"]})
    try:
        async with ops_engine.begin() as conn:
            await conn.execute(text("SELECT voice_phone_assign(:n, :t, :a, 'ops:test')"),
                               {"n": number, "t": globex["tenant"], "a": aid})
        assert await checker.count(globex["tenant"]) == before                 # asistan var: yetim değil
        async with tenant_session(sessions, globex["tenant"]) as s:
            await s.execute(text("DELETE FROM assistants WHERE id = :a"), {"a": aid})
        counts = await checker.count(globex["tenant"])
        assert counts["voice_phone_numbers.assistant"] == before["voice_phone_numbers.assistant"] + 1
        async with ops_engine.connect() as conn:                                # kendiliğinden kapanmadı
            assert (await conn.execute(text("SELECT enabled FROM voice_phone_numbers WHERE number = :n"),
                                       {"n": number})).scalar_one() is True
        async with ops_engine.begin() as conn:
            await conn.execute(text("SELECT voice_phone_disable(:n, 'ops:test')"), {"n": number})
        assert await checker.count(globex["tenant"]) == before                 # kapalı numara sayılmaz
    finally:
        async with owner_engine.begin() as conn:
            await conn.execute(text("DELETE FROM voice_phone_numbers WHERE number = :n"), {"n": number})


async def test_dangling_general_chat_collection_is_counted_not_deleted(integrity, tenants):
    """GY: genel sohbetin bağı FK'sız (ADR-060); silinmiş (hiç olmamış) koleksiyona bağ yetim sayılır, silinmez."""
    checker, sessions = integrity
    globex = tenants["globex"]
    before = await checker.count(globex["tenant"])
    ghost = uuid.uuid4()
    async with tenant_session(sessions, globex["tenant"]) as s:
        await s.execute(text("INSERT INTO general_assistant_collections (tenant_id, collection_id) VALUES (:t, :c)"),
                        {"t": globex["tenant"], "c": ghost})
    counts = await checker.count(globex["tenant"])
    assert counts["general_assistant_collections.collection"] == before["general_assistant_collections.collection"] + 1
    async with tenant_session(sessions, globex["tenant"]) as s:          # kendiliğinden silinmedi
        assert (await s.execute(text("SELECT count(*) FROM general_assistant_collections WHERE collection_id = :c"),
                                {"c": ghost})).scalar() == 1
        await s.execute(text("DELETE FROM general_assistant_collections WHERE collection_id = :c"), {"c": ghost})
    assert await checker.count(globex["tenant"]) == before
