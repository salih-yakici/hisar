"""Asistan sürümleri (göç 0036, ADR-043): yayın kaydı değişmez — güncellenemez, tek başına silinemez; asistanla
birlikte (CASCADE) gider. RLS kurumları ayırır."""
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from hisar_core.db import tenant_session


async def test_versions_are_immutable_but_go_with_their_assistant(app_sessions, tenants):
    acme = tenants["acme"]
    t, a = acme["tenant"], acme["assistant"]
    with pytest.raises(DBAPIError, match="değiştirilemez"):
        async with tenant_session(app_sessions, t) as s:
            await s.execute(text("UPDATE assistant_versions SET note = 'x' WHERE tenant_id = :t AND assistant_id = :a"),
                            {"t": t, "a": a})
    with pytest.raises(DBAPIError, match="değiştirilemez"):
        async with tenant_session(app_sessions, t) as s:
            await s.execute(text("DELETE FROM assistant_versions WHERE tenant_id = :t AND assistant_id = :a"),
                            {"t": t, "a": a})

    other = uuid.uuid4()
    async with tenant_session(app_sessions, t) as s:
        await s.execute(text("INSERT INTO assistants (id, tenant_id, slug, name, definition) "
                             "VALUES (:id, :t, 'gecici', 'Geçici', '{}'::jsonb)"), {"id": other, "t": t})
        await s.execute(text("INSERT INTO assistant_versions (tenant_id, assistant_id, version, definition, "
                             "collection_ids, fingerprint, note, published_by) "
                             "VALUES (:t, :a, 1, '{}'::jsonb, '{}', 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'n', 'u')"), {"t": t, "a": other})
    async with tenant_session(app_sessions, t) as s:
        await s.execute(text("DELETE FROM assistants WHERE tenant_id = :t AND id = :a"), {"t": t, "a": other})
    async with tenant_session(app_sessions, t) as s:
        left = (await s.execute(text("SELECT count(*) FROM assistant_versions WHERE tenant_id = :t "
                                     "AND assistant_id = :a"), {"t": t, "a": other})).scalar()
    assert left == 0                                                           # asistan silinince sürümleri de


async def test_version_cannot_be_written_for_other_tenant(app_sessions, tenants):
    acme, globex = tenants["acme"], tenants["globex"]
    with pytest.raises(DBAPIError):
        async with tenant_session(app_sessions, acme["tenant"]) as s:
            await s.execute(text("INSERT INTO assistant_versions (tenant_id, assistant_id, version, definition, "
                                 "collection_ids, fingerprint, note, published_by) "
                                 "VALUES (:t, :a, 9, '{}'::jsonb, '{}', 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa', 'n', 'u')"),
                            {"t": globex["tenant"], "a": globex["assistant"]})


async def test_skill_versions_are_immutable_and_closed_to_ro(app_sessions, tenants, urls):
    """Kurum skill'i (göç 0037, ADR-045): sürüm değişmez; içerik kurumundur — hisar_ro okuyamaz."""
    from hisar_core.db import make_engine

    t = tenants["acme"]["tenant"]
    with pytest.raises(DBAPIError, match="değiştirilemez"):
        async with tenant_session(app_sessions, t) as s:
            await s.execute(text("UPDATE tenant_skill_versions SET body = 'x' WHERE tenant_id = :t"), {"t": t})
    with pytest.raises(DBAPIError, match="değiştirilemez"):
        async with tenant_session(app_sessions, t) as s:
            await s.execute(text("DELETE FROM tenant_skill_versions WHERE tenant_id = :t"), {"t": t})
    ro = make_engine(urls["ro"])
    try:
        with pytest.raises(DBAPIError):
            async with ro.connect() as conn:
                await conn.execute(text("SELECT body FROM tenant_skill_versions"))
    finally:
        await ro.dispose()


async def test_skill_repository_round_trip_on_real_postgres(app_sessions, tenants):
    """Kurum skill deposu gerçek Postgres'te: oluştur, yayınla, yayınlananlar, kullanım (jsonb sorguları)."""
    from modules.studio.adapters.pg_skills import PgSkillRepository
    from modules.studio.contract import SkillContent

    t = tenants["globex"]["tenant"]
    content = SkillContent("Deneme", "d", "task", "Jira", "GÖVDE", (("references/a.md", "A"),))
    async with tenant_session(app_sessions, t) as s:
        repo = PgSkillRepository(s, t)
        await repo.create("deneme-skill", content, "u")
        assert (await repo.get("deneme-skill")).has_unpublished_changes
        assert await repo.add_version("deneme-skill", content, "İlk", 0, "u") == 1
    async with tenant_session(app_sessions, t) as s:
        repo = PgSkillRepository(s, t)
        skill = await repo.get("deneme-skill")
        assert skill.published_version == 1 and not skill.has_unpublished_changes
        published = await repo.published()
        assert published == {"deneme-skill": (1, content)}                     # tohumdaki taslak yayında değil
        assert await repo.usage("deneme-skill") == []
        await repo.delete("deneme-skill")                                     # sürümler zincirleme gider
        assert await repo.get("deneme-skill") is None


async def test_generated_files_closed_to_ro(urls):
    """Üretilen dosya kaydı (göç 0038, ADR-042): içerik kurumun; hisar_ro okuyamaz."""
    from hisar_core.db import make_engine

    ro = make_engine(urls["ro"])
    try:
        with pytest.raises(DBAPIError):
            async with ro.connect() as conn:
                await conn.execute(text("SELECT name FROM generated_files"))
        with pytest.raises(DBAPIError):
            async with ro.connect() as conn:
                await conn.execute(text("SELECT input_schema FROM assistant_mock_tools"))
        for table, column in (("mcp_tools", "description"), ("tenant_webhooks", "secret"),
                              ("webhook_deliveries", "payload"), ("tool_rules", "conditions"),
                              ("api_connections", "secret_enc"), ("api_operations", "path"),
                              ("change_requests", "payload"), ("tenant_sandbox_domains", "domain"),
                              ("mcp_oauth_clients", "client_secret_enc"), ("mcp_user_links", "subject"),
                              ("agent_tasks", "instructions"),
                              ("task_events", "body"), ("task_auto_writes", "args_hash"),
                              ("voice_lexicon_entries", "term"), ("voice_profiles", "owner_name"),
                              ("voice_consents", "phrase"), ("voice_syntheses", "actor"),
                              ("voice_batches", "name"), ("voice_batch_items", "summary"),
                              ("voice_design_candidates", "sample_key"), ("voice_calls", "actor"),
                              ("voice_call_turns", "text")):
            with pytest.raises(DBAPIError):
                async with ro.connect() as conn:
                    await conn.execute(text(f"SELECT {column} FROM {table}"))
    finally:
        await ro.dispose()


async def test_test_environment_pointer_and_embed_environment(app_sessions, tenants):
    """ADR-047: test etiketi ayrı sürümü gösterir; üretime alma yeni sürüm açmaz; gömme ortamı saklanır."""
    from modules.studio.adapters.pg_assistants import PgAssistantRepository
    from modules.studio.adapters.pg_embeds import PgEmbedRepository
    from modules.studio.contract import Definition, EmbedSettings
    acme = tenants["acme"]
    async with tenant_session(app_sessions, acme["tenant"]) as s:
        repo = PgAssistantRepository(s, acme["tenant"])
        before = await repo.get(acme["assistant"])
        v = await repo.add_version(acme["assistant"], Definition("strong", "Test talimatı", ()), (), {}, "b" * 64,
                                   "Test", "u", target="test")
        a = await repo.get(acme["assistant"])
        assert (a.published_version, a.test_version) == (before.published_version, v)
        await repo.point(acme["assistant"], v, test=False, production=True)
        a = await repo.get(acme["assistant"])
        assert (a.published_version, a.test_version) == (v, v)
        embeds = PgEmbedRepository(s, acme["tenant"])
        original = await embeds.get(acme["assistant"])
        await embeds.save(acme["assistant"], EmbedSettings(True, ("https://x.test",), False, "test"))
        assert (await embeds.get(acme["assistant"])).environment == "test"
        await embeds.save(acme["assistant"], original)                 # tohum verisi diğer testler için


async def test_showcase_flags_come_from_published_version(app_sessions, tenants):
    """YT3 adım 8a: vitrinin sesli / kod çalıştırma bayrakları yayın sürümünden (taslaktan değil)."""
    from modules.studio.adapters.pg_assistants import PgAssistantRepository
    from modules.studio.contract import Definition, VoiceChannel
    t, aid = tenants["acme"]["tenant"], uuid.uuid4()
    async with tenant_session(app_sessions, t) as s:
        await s.execute(text("INSERT INTO assistants (id, tenant_id, slug, name, definition) "
                             "VALUES (:id, :t, 'vitrin-bayrak', 'Vitrin', '{\"code_exec\": true}'::jsonb)"),
                        {"id": aid, "t": t})
        repo = PgAssistantRepository(s, t)
        a = await repo.get(aid)
        assert (a.definition.code_exec, a.published_voice, a.published_code_exec) == (True, False, False)
        await repo.add_version(aid, Definition("strong", "x", (), code_exec=True, voice=VoiceChannel()), (), {},
                               "c" * 64, "Sesli", "u")
        a = await repo.get(aid)
        assert (a.published_voice, a.published_code_exec) == (True, True)
        await s.execute(text("DELETE FROM assistants WHERE tenant_id = :t AND id = :a"), {"t": t, "a": aid})
