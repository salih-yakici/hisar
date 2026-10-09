"""Genel asistan (göç 0028, ADR-037): kurum ayarı RLS'li ve satır yoksa varsayılan; agent-service aynı ayarı okur;
`general` konuşması asistan / koleksiyon kimliği taşımaz; hedefsiz geri bildirim olur; geçmiş hedef adlarıyla."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from portal_api.domain.conversation import GENERAL, StoredMessage, Target
from portal_api.domain.feedback import FeedbackInput
from portal_api.repositories.conversations import PgConversationRepository
from portal_api.repositories.feedback import PgFeedbackRepository
from portal_api.repositories.general_assistant import PgGeneralAssistantRepository


async def test_settings_default_save_isolation_and_agent_store(app_engine, tenants):
    from agent_service.adapters.assistant_store_db import DbAssistantStore

    acme, globex = tenants["acme"], tenants["globex"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    store = DbAssistantStore(sessions)
    assert await store.general(acme["tenant"]) == (True, "")                     # satır yok: açık, talimatsız
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgGeneralAssistantRepository(s, acme["tenant"])
        assert (await repo.get()).enabled is True
        await repo.save(False, "Resmi yaz.", "sahip@acme.test")
        await repo.save(False, "Resmi ve kısa yaz.", "sahip@acme.test")        # upsert
        got = await repo.get()
        assert (got.enabled, got.instructions, got.changed_by) == (False, "Resmi ve kısa yaz.", "sahip@acme.test")
    assert await store.general(acme["tenant"]) == (False, "Resmi ve kısa yaz.")
    assert await store.general(globex["tenant"]) == (True, "")                 # RLS: başka kurumun ayarı değil
    async with tenant_session(sessions, globex["tenant"]) as s:
        assert (await s.execute(text("SELECT count(*) FROM tenant_general_assistant"))).scalar() == 0
    async with tenant_session(sessions, acme["tenant"]) as s:                   # öteki testler varsayılanı görsün
        await PgGeneralAssistantRepository(s, acme["tenant"]).save(True, "", "test")


async def test_general_conversation_feedback_and_named_history(app_engine, tenants):
    acme = tenants["acme"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme["tenant"]) as s:
        repo = PgConversationRepository(s, acme["tenant"])
        general = await repo.create(acme["user"], GENERAL, "E-posta taslağı")
        locked = await repo.get(acme["user"], general.id, lock=True)
        await repo.append(locked, [StoredMessage(0, "user", "Taslak yaz"), StoredMessage(0, "assistant", "Tamam")])
        other = await repo.create(acme["user"], Target("assistant", acme["assistant"]), "İzin")
        listed = await repo.list(acme["user"], None, 50)
        assert {(c.target.kind, c.target.id, c.target_name) for c in listed} == {
            ("general", None, None), ("assistant", acme["assistant"], "Doküman")}
        assert [c.id for c in await repo.list(acme["user"], GENERAL, 50)] == [general.id]
        await PgFeedbackRepository(s, acme["tenant"]).upsert(acme["user"], general.id, 1, GENERAL,
                                                            FeedbackInput(1, None, None, False), None, None, [])
    async with tenant_session(sessions, acme["tenant"]) as s:                    # general'de kimlik olamaz
        with pytest.raises(IntegrityError):
            await s.execute(text("""
                INSERT INTO conversations (tenant_id, user_id, target_kind, assistant_id, title)
                VALUES (:t, :u, 'general', :a, 'x')"""), {"t": acme["tenant"], "u": acme["user"], "a": acme["assistant"]})
    async with tenant_session(sessions, acme["tenant"]) as s:                   # öteki testlerin sayımları bozulmasın
        repo = PgConversationRepository(s, acme["tenant"])
        for conv in (general, other):
            assert await repo.delete(acme["user"], conv.id)
