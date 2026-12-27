"""connections tabloları: `ConnectionsTablesFor` (portalın kiracı işlemine bağlanan fabrika) ve içindeki depolar —
`McpRepository` (`McpLookup` onun okuma yüzü), `ToolRuleRepository` (`ToolRuleLookup` onun okuma yüzü),
`ApiConnectionRepository` ve `GroupReferences` (bağlantı kayıtlarındaki grup yolları) (ANAYASA §9 sözleşme testi;
DZ3 A1). Aynı testler sahte kapsama (`FakeMcp`, `FakeToolRules`, `FakeApiConnections`, `FakeConnectionGroupRefs`) ve
Postgres'e (`PgConnectionsTables`: `PgMcpRepository`, `PgToolRuleRepository`, `PgApiConnectionRepository`,
`PgConnectionGroupRefs`; RLS).

Kullanıcı tarafı — connections servisleri (bağlantı, açılış saga'sı, kurallar, REST API, OAuth), studio (`McpLookup`:
onaylı bağlantı, yazma araçları, bağımlılık uyarısı), conversations (çağrı planı), harness (`ToolRuleLookup`: görevin
`auto` kuralları) ve platform (grup silme: sayım ve temizlik aynı işlemde) şuna dayanır:
- başka kurumun bağlantısı, kuralı ve REST tanımı yokmuş gibi: okuma None / boş, yazım ve silme sessizce etkisiz;
- kısa ad kurumda tekil (`mcp_connection_exists` 409); yeni bağlantı `pending` + `provisioning`, liste oluşturma
  sırasıyla; açılış bitince (`ready` / `failed`) şifreli sır silinir, kimlik türü kalır;
- araç kataloğu verilen listeyle değişir (listede olmayan kalkar), ada göre sıralı, şemasız araç `{"type": "object"}`;
  `save_catalog` yeni eklenen araç sayısını döner; katalog yaşı araç yoksa None;
- bağlı hesaplar bağlanma sırasıyla (yeniden bağlanan sona), sayımlar bağlantı başına; bağlantı silinince katalog,
  kurallar, REST tanımı, OAuth istemcisi ve bağlı hesaplar da gider;
- kurallar kurumun sırasıyla, yeni kural sona; güncellemede sıra korunur; kuralın bağlantı adı bağlantı kimliğinden;
- grup yolu ve alt yolları yalnızca kullanır listesinde sayılır ve temizlenir (tek kademe); `sole_use` kullanır listesi
  yalnızca o ağaçtan olanlar; `granted` tam eşleşme, ada göre sıralı;
- sağlık `unknown` başlar; başka kurum göremez, yazamaz; işlem tanımı değiştiyse ya da aynı durum yeni yazıldıysa
  yazım etkisiz (ARC).
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

import pytest

from hisar_core.db import tenant_session
from hisar_core.errors import AppError
from modules.connections.adapters.pg_tables import PgConnectionsTables
from modules.connections.contract import (
    Condition,
    Health,
    HealthSource,
    HealthStatus,
    McpLookup,
    McpTool,
    ToolRule,
    ToolRuleLookup,
)
from modules.connections.domain.api_tools import manual_operation
from modules.connections.domain.oauth import OAuthClient
from tests.contracts.connections.support import READ, WRITE, code, made


@asynccontextmanager
async def tables(side, tenant) -> AsyncIterator:
    """Postgres: fabrika (`PgConnectionsTables`) açık bir kiracı oturumunda; sahte: kapsamın aynı alanları."""
    if side.fake:
        async with side.scope(tenant) as uow:
            yield SimpleNamespace(mcp=uow.mcp, api_connections=uow.api_connections, tool_rules=uow.tool_rules,
                                  group_refs=next(r for r in uow.group_references if r.kind == "connection"))
        return
    async with tenant_session(side.sessions, tenant) as s:
        yield PgConnectionsTables(s, tenant)


async def test_mcp_repository(scope):
    async with made(scope) as m:
        first = await m.new(provisioned=False, approved=False)
        second = await m.new(identity_mode="mixed")
        async with tables(scope, scope.acme) as t:
            lookup: McpLookup = t.mcp
            listed = [c.id for c in await lookup.list()]
            approved = await lookup.approved_slugs()            # DZ4 adım 8: yalnızca onaylı bağlantılar (ADR-021)
            got = await t.mcp.get(first.id)
            auth = await t.mcp.provision_secret(first.id)
        assert listed.index(first.id) < listed.index(second.id)
        assert first.slug not in approved and second.slug in approved
        assert (got.status, got.provision_status, got.server_id, got.enabled_tools, got.write_tools, got.kind,
                got.identity_mode, got.allowed_groups, got.catalog_subject, got.reviewed_at, got.review_note) == (
            "pending", "provisioning", None, (), (), "mcp", "tenant", (), None, None, None)
        assert auth == ("none", None) and second.user_server_name == second.server_name + "_k"

        with pytest.raises(AppError) as e:
            async with tables(scope, scope.acme) as t:
                await t.mcp.create(first.slug, "Aynı", None, first.url, "on-prem", "x", None)
        assert code(e) == ("mcp_connection_exists", 409)

        async with tables(scope, scope.acme) as t:                  # açılış saga'sı: sır yalnızca açılış süresince
            await t.mcp.set_provision_secret(first.id, "sifreli")
            during = await t.mcp.provision_secret(first.id)
            await t.mcp.set_servers(first.id, str(first.id), None)
            await t.mcp.set_provision_status(first.id, "ready")
            after = await t.mcp.provision_secret(first.id)
            await t.mcp.set_status(first.id, "approved", "not")
            await t.mcp.set_tools(first.id, ("oku",), ("yaz",))
            await t.mcp.set_context(first.id, "Site: merkez")
            await t.mcp.set_note(first.id, "yeni not")
            await t.mcp.set_allowed_groups(first.id, ("ik",))
            await t.mcp.set_catalog_subject(first.id, "kc-acme")
            changed = await t.mcp.get(first.id)
        assert during == ("none", "sifreli") and after == ("none", None)
        assert (changed.server_id, changed.provision_status, changed.status, changed.review_note,
                changed.enabled_tools, changed.write_tools, changed.context, changed.allowed_groups,
                changed.catalog_subject) == (str(first.id), "ready", "approved", "yeni not", ("oku",), ("yaz",),
                                             "Site: merkez", ("ik",), "kc-acme")
        assert changed.reviewed_at is not None

        async with tables(scope, scope.globex) as t:                # başka kurum: görünmez, yazım etkisiz
            assert await t.mcp.get(first.id) is None and first.id not in {c.id for c in await t.mcp.list()}
            assert await t.mcp.provision_secret(first.id) == (None, None) and await t.mcp.catalog(first.id) == []
            await t.mcp.set_status(first.id, "rejected", "x")
            await t.mcp.set_tools(first.id, ())
            await t.mcp.set_context(first.id, None)
            await t.mcp.set_note(first.id, None)
            await t.mcp.set_allowed_groups(first.id, ())
            await t.mcp.set_servers(first.id, "x", None)
            await t.mcp.set_provision_status(first.id, "failed")
            await t.mcp.set_provision_secret(first.id, "x")
            await t.mcp.set_catalog_subject(first.id, "x")
            await t.mcp.delete(first.id)
            await t.mcp.set_status(uuid4(), "approved", None)          # olmayan: sessizce
        async with tables(scope, scope.acme) as t:
            assert await t.mcp.get(first.id) == changed


async def test_mcp_catalog_oauth_client_and_links(scope):
    plain = McpTool("a_arac", "A", "Şemasız", True, schema_tokens=3)
    shaped = replace(WRITE, input_schema={"type": "object", "properties": {"gun": {"type": "integer"}}})
    async with made(scope) as m:
        c = await m.new(identity_mode="user")
        other = await m.new(identity_mode="user")
        theirs = await m.new(scope.globex, identity_mode="user")
        async with tables(scope, scope.acme) as t:
            assert await t.mcp.catalog_age_h(c.id) is None
            assert await t.mcp.save_catalog(c.id, [shaped, READ, plain]) == 3
            lookup: McpLookup = t.mcp
            listed = await lookup.catalog(c.id)
            age = await t.mcp.catalog_age_h(c.id)
        assert [x.name for x in listed] == ["a_arac", "izin_bakiyesi", "izin_talebi_olustur"]
        assert listed[0] == replace(plain, input_schema={"type": "object"}) and listed[2] == shaped
        assert 0 <= age < 1
        async with tables(scope, scope.acme) as t:
            assert await t.mcp.save_catalog(c.id, [READ, replace(plain, description="Yeni")]) == 0
            await t.mcp.reset_embeddings(c.id)
            assert [(x.name, x.description) for x in await t.mcp.catalog(c.id)] == [("a_arac", "Yeni"),
                                                                                   ("izin_bakiyesi", "Kalan izin")]

        client = OAuthClient("https://as.example.com", "https://as.example.com/a", "https://as.example.com/t", "dcr",
                             "c1", "sifreli", ("read",))
        async with tables(scope, scope.acme) as t:
            assert await t.mcp.oauth_client(c.id) is None
            await t.mcp.save_oauth_client(c.id, client)
            await t.mcp.save_oauth_client(c.id, replace(client, client_id="c2"))      # yeniden: üzerine yazar
            assert await t.mcp.oauth_client(c.id) == replace(client, client_id="c2")
        async with tables(scope, scope.globex) as t:
            assert await t.mcp.oauth_client(c.id) is None

        for subject, connection in (("u1", c), ("u2", c), ("u1", other)):    # ayrı işlemler: zaman sırası
            async with tables(scope, scope.acme) as t:
                await t.mcp.link_user(connection.id, subject)
        async with tables(scope, scope.globex) as t:
            await t.mcp.link_user(theirs.id, "u1")
        async with tables(scope, scope.acme) as t:
            await t.mcp.link_user(c.id, "u1")                                 # yeniden bağlanan sona
        async with tables(scope, scope.acme) as t:
            assert await t.mcp.linked_users(c.id) == ["u2", "u1"]
            counts = await t.mcp.link_counts()
            assert (counts[c.id], counts[other.id]) == (2, 1) and theirs.id not in counts
            assert set(await t.mcp.links_of("u1")) == {c.id, other.id}
            await t.mcp.unlink_user(c.id, "u2")
            await t.mcp.unlink_everywhere("u1")
            assert await t.mcp.links_of("u1") == {} and c.id not in await t.mcp.link_counts()
        async with tables(scope, scope.globex) as t:                           # başka kurumun bağı kalır
            assert set(await t.mcp.links_of("u1")) == {theirs.id}

        async with tables(scope, scope.acme) as t:                             # silme: katalog, istemci, bağlar
            await t.mcp.link_user(c.id, "u3")
            await t.mcp.delete(c.id)
        async with tables(scope, scope.acme) as t:
            assert await t.mcp.get(c.id) is None and await t.mcp.catalog(c.id) == []
            assert await t.mcp.oauth_client(c.id) is None and c.id not in await t.mcp.link_counts()
            assert await t.mcp.links_of("u3") == {}


async def test_tool_rule_repository(scope):
    rule = ToolRule(None, "Birinci", "?", "izin_talebi_olustur", (Condition("gun", "gt", 3),), "approve", "Sor",
                    ("dokuman",), ("portal",), approvers=("onayci",))
    async with made(scope) as m:
        c = await m.new()
        d = await m.new()
        async with tables(scope, scope.acme) as t:
            first = await t.tool_rules.create(rule, c.id, "kc-acme")
            second = await t.tool_rules.create(replace(rule, name="İkinci", tool="*", effect="deny"), d.id, "kc-acme")
            lookup: ToolRuleLookup = t.tool_rules
            listed = [r for r in await lookup.list() if r.id in (first, second)]
            got = await t.tool_rules.get(first)
        assert [r.id for r in listed] == [first, second] and listed[0].position < listed[1].position
        assert got == replace(rule, id=first, connection=c.slug, position=got.position)    # ad bağlantı kimliğinden
        assert listed[1].connection == d.slug

        async with tables(scope, scope.acme) as t:
            await t.tool_rules.update(first, replace(rule, name="Yeni", enabled=False, conditions=()), d.id)
            updated = await t.tool_rules.get(first)
        assert (updated.name, updated.enabled, updated.conditions, updated.connection, updated.position) == (
            "Yeni", False, (), d.slug, got.position)

        async with tables(scope, scope.globex) as t:                           # başka kurum: görünmez, etkisiz
            assert await t.tool_rules.get(first) is None
            assert first not in {r.id for r in await t.tool_rules.list()}
            await t.tool_rules.update(first, rule, c.id)
            await t.tool_rules.reorder([first])
            await t.tool_rules.delete(first)
        async with tables(scope, scope.acme) as t:
            assert await t.tool_rules.get(first) == updated
            await t.tool_rules.reorder([second, first])
            positions = {r.id: r.position for r in await t.tool_rules.list()}
            assert (positions[second], positions[first]) == (0, 1)
            await t.tool_rules.delete(first)
            assert await t.tool_rules.get(first) is None
            await t.mcp.delete(d.id)                                           # kural bağlantıyla gider
            assert await t.tool_rules.get(second) is None


OPS = [manual_operation({"method": "get", "path": "/izin/{no}", "name": "izin_bakiyesi",
                         "description": "Personel numarasına göre kalan yıllık izin gününü getirir.",
                         "params": [{"name": "no", "in": "path"}]}),
       manual_operation({"method": "post", "path": "/talepler", "name": "talep_olustur",
                         "description": "Personel adına izin talebi oluşturur; gün sayısı ve personel numarası.", "body": {"type": "object"},
                         "body_required": True})]


async def test_api_connection_repository(scope):
    async with made(scope) as m:
        c = await m.new(kind="api")
        async with tables(scope, scope.acme) as t:
            await t.api_connections.create(c.id, "api_key_header", "X-API-Key", "sifreli", "openapi", "İK", "1.0", OPS)
            info = await t.api_connections.get(c.id)
            ops = await t.api_connections.operations(c.id)
        assert (info.connection_id, info.auth, info.auth_name, info.has_secret, info.source, info.spec_title,
                info.spec_version) == (c.id, "api_key_header", "X-API-Key", True, "openapi", "İK", "1.0")
        assert ops == OPS

        async with tables(scope, scope.globex) as t:                           # başka kurum: görünmez, etkisiz
            assert await t.api_connections.get(c.id) is None and await t.api_connections.operations(c.id) == []
            await t.api_connections.set_secret(c.id, "none", None, None)
        async with tables(scope, scope.acme) as t:
            assert (await t.api_connections.get(c.id)).has_secret is True
            await t.api_connections.set_secret(c.id, "bearer", None, "yeni")
            assert (await t.api_connections.get(c.id)).auth_name is None
            await t.api_connections.set_secret(c.id, "none", None, None)
            info = await t.api_connections.get(c.id)
            assert (info.auth, info.auth_name, info.has_secret) == ("none", None, False)
            await t.mcp.delete(c.id)                                           # REST tanımı bağlantıyla gider
            assert await t.api_connections.get(c.id) is None and await t.api_connections.operations(c.id) == []


async def test_health(scope):
    slow = Health(HealthStatus.SLOW, "timeout", 3200, source=HealthSource.CHECK)
    ok = Health(HealthStatus.OK, None, 40, source=HealthSource.USE)
    seen, other = OPS
    async with made(scope) as m:
        c = await m.new(kind="api")
        async with tables(scope, scope.acme) as t:
            await t.api_connections.create(c.id, "none", None, None, "manual", None, None, OPS)
            assert (await t.mcp.get(c.id)).health == Health()                               # henüz denenmedi
            assert await t.api_connections.operations_health(c.id) == {o.name: Health() for o in OPS}
        async with tables(scope, scope.globex) as t:                           # başka kurum: görünmez, etkisiz
            await t.mcp.set_health(c.id, slow)
            assert await t.api_connections.record_health(c.id, seen, slow, every_s=0) is False
            assert await t.api_connections.operations_health(c.id) == {}
        async with tables(scope, scope.acme) as t:
            assert (await t.mcp.get(c.id)).health == Health()
            await t.mcp.set_health(c.id, slow)
            assert await t.api_connections.record_health(c.id, seen, slow, every_s=0) is True
        async with tables(scope, scope.acme) as t:
            got = (await t.mcp.get(c.id)).health
            assert (got.status, got.reason, got.latency_ms, got.source) == ("slow", "timeout", 3200, None)
            assert got.checked_at is not None
            health = await t.api_connections.operations_health(c.id)
            assert replace(health[seen.name], checked_at=None) == slow and health[other.name] == Health()
            for stale in (replace(seen, path="/eski/{no}"), replace(seen, method="post"), replace(seen, params=()),
                          replace(seen, body={"type": "object"}), replace(seen, name="yok")):
                assert await t.api_connections.record_health(c.id, stale, ok, every_s=0) is False
            assert await t.api_connections.record_health(c.id, seen, slow, every_s=60) is False     # aynı durum, yeni
            assert await t.api_connections.record_health(c.id, seen, ok, every_s=60) is True        # durum değişti
            assert (await t.api_connections.operations_health(c.id))[seen.name].source == "use"


async def test_group_references(scope):
    root, other = f"g{uuid4().hex[:8]}", f"h{uuid4().hex[:8]}"
    async with made(scope) as m:
        a = await m.new(name=f"C {root}", groups=(f"{root}/bordro", other))
        b = await m.new(name=f"B {root}", groups=(root,))
        c = await m.new(name=f"A {root}", groups=(f"{root}x",))                   # başka ağaç (önek değil)
        async with tables(scope, scope.acme) as t:
            refs = t.group_refs
            assert refs.kind == "connection"
            assert (await refs.count(root), await refs.sole_use(root)) == (2, 1)
            assert [g.id for g in await refs.granted((root,))] == [str(b.id)]           # tam eşleşme
            granted = await refs.granted((f"{root}/bordro", root, f"{root}x"))
            assert [g.name for g in granted] == [c.name, b.name, a.name]                 # ada göre
            assert granted[2].kind == "connection" and granted[2].grants.allowed == (f"{root}/bordro", other)
        async with tables(scope, scope.globex) as t:
            assert (await t.group_refs.count(root), await t.group_refs.remove(root)) == (0, 0)
        async with tables(scope, scope.acme) as t:
            assert await t.group_refs.remove(root) == 2
            assert await t.group_refs.count(root) == 0
            got = {x.id: x for x in await t.mcp.list()}
        assert (got[a.id].allowed_groups, got[b.id].allowed_groups, got[c.id].allowed_groups) == (
            (other,), (), (f"{root}x",))
