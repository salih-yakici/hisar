"""ADR-072 / göç 0062 gerçek SQL: bağlantının kimlik kipi ve karma kipte ikinci sunucu; OAuth istemcisi (sır şifreli)
gidiş-dönüş; kiracı ayrımı (RLS); bağlantı silinince istemci gider; karma kip ikinci sunucusuz yazılamaz."""
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.db import tenant_session
from hisar_core.secretbox import SecretBox
from modules.connections.adapters.pg_mcp import PgMcpRepository
from modules.connections.domain.oauth import OAuthClient

BOX = SecretBox("k" * 40)


async def test_identity_mode_oauth_client_and_isolation(app_engine, tenants):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        repo = PgMcpRepository(s, acme)
        cid = await repo.create("jira", "Jira", None, "https://mcp.example.com/v1/mcp", "cloud", "hacme_jira",
                                None, None, identity_mode="mixed", user_server_name="hacme_jira_k")
        assert (await repo.get(cid)).provision_status == "provisioning"                # açılış saga'sı (DZ3 A3)
        await repo.set_servers(cid, "s1", "s2")
        got = await repo.get(cid)
        assert (got.identity_mode, got.user_server_name, got.user_server_id) == ("mixed", "hacme_jira_k", "s2")
        client = OAuthClient("https://mcp.example.com", "https://mcp.example.com/authorize",
                             "https://mcp.example.com/token", "dcr", "cid-1", BOX.seal("gizli", f"oauth:{cid}"),
                             ("read", "write"))
        await repo.save_oauth_client(cid, client)
        await repo.set_catalog_subject(cid, "kc-sub-admin")
        assert await repo.oauth_client(cid) == client
        assert BOX.open((await repo.oauth_client(cid)).client_secret_enc, f"oauth:{cid}") == "gizli"
        assert (await repo.get(cid)).catalog_subject == "kc-sub-admin"
        raw = (await s.execute(text("SELECT client_secret_enc FROM mcp_oauth_clients WHERE connection_id = :c"),
                               {"c": cid})).scalar_one()
        assert "gizli" not in raw                                                     # şifreli
    async with tenant_session(sessions, globex) as s:                               # ANAYASA §7.1 + RLS
        assert await PgMcpRepository(s, globex).oauth_client(cid) is None
        n = (await s.execute(text("SELECT count(*) FROM mcp_oauth_clients WHERE connection_id = :c"),
                             {"c": cid})).scalar_one()
        assert n == 0
    async with tenant_session(sessions, acme) as s:
        await PgMcpRepository(s, acme).delete(cid)
        left = (await s.execute(text("SELECT count(*) FROM mcp_oauth_clients WHERE connection_id = :c"),
                                {"c": cid})).scalar_one()
        assert left == 0                                                              # CASCADE


async def test_user_links_registry(app_engine, tenants):
    """Göç 0063: bağlı hesap kaydı (belirteç yok) — sayım, kullanıcının bağlantıları, kiracı ayrımı, bağlantıyla silinir."""
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    async with tenant_session(sessions, acme) as s:
        repo = PgMcpRepository(s, acme)
        cid = await repo.create("kisisel", "Kişisel", None, "https://mcp.example.com/mcp", "cloud", "hacme_kisisel",
                                None, None, identity_mode="user")
        await repo.set_servers(cid, "s9", None)
        await repo.link_user(cid, "ayse")
        await repo.link_user(cid, "ali")
        await repo.link_user(cid, "ayse")                                 # yeniden bağlama: tek satır
        assert await repo.linked_users(cid) == ["ali", "ayse"] and (await repo.link_counts())[cid] == 2
        assert set(await repo.links_of("ayse")) == {cid}
        await repo.unlink_user(cid, "ali")
        assert await repo.linked_users(cid) == ["ayse"]
    async with tenant_session(sessions, globex) as s:
        assert cid not in await PgMcpRepository(s, globex).link_counts()      # RLS
        assert await PgMcpRepository(s, globex).links_of("ayse") == {}
    async with tenant_session(sessions, acme) as s:
        await PgMcpRepository(s, acme).unlink_everywhere("ayse")
        assert await PgMcpRepository(s, acme).links_of("ayse") == {}
        await PgMcpRepository(s, acme).link_user(cid, "veli")
        await PgMcpRepository(s, acme).delete(cid)
        left = (await s.execute(text("SELECT count(*) FROM mcp_user_links WHERE connection_id = :c"),
                                {"c": cid})).scalar_one()
        assert left == 0                                                        # CASCADE


async def test_mixed_mode_requires_second_server(app_engine, tenants):
    acme = tenants["acme"]["tenant"]
    sessions = async_sessionmaker(app_engine, expire_on_commit=False)
    with pytest.raises(IntegrityError):
        async with tenant_session(sessions, acme) as s:
            await s.execute(text("""INSERT INTO mcp_connections (tenant_id, slug, name, url, hosting, server_name,
                                    identity_mode) VALUES (:t, 'karma', 'Karma', 'https://x.example.com', 'cloud',
                                    'hacme_karma', 'mixed')"""), {"t": acme})
