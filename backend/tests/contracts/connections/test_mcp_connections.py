"""connections `McpConnections` ve `ConnectionAccess` (ANAYASA §9 sözleşme testi; DZ3 A1). Aynı gerçek servisler
(`McpService` + açılış saga'sının adımları `ConnectionProvisioning`, `ConnectionAccessService`) sahte kapsamla
(`FakeMcp`, `FakeIdempotency`, `FakeAudit`, `FakeJobs`) ve Postgres kapsamıyla (`PgTenantScope`: `PgMcpRepository`,
`PgIdempotency`, `PgAuditLog`, DBOS kuyruğu kaydedici istemciyle; RLS). Kurum sırrı her iki tarafta gerçek
`LocalCrypto` ile şifrelenir ve açılışta çözülür.

LiteLLM MCP yönetimi dış bileşendir: iki tarafta da `FakeMcpGateway` (CI). Geçidin kendisi (`LiteLLMMcp`: aynı kimlikle
ikinci kayıt ve silme tekrarı güvenli) canlı testte: tests/live/test_mcp_server_idempotent_live.py. Açılış iş akışı
DBOS'ta gerçek koşu ve `DbosJobResults`: tests/db/test_connection_provision.py; burada bekleme anında aynı adımlar
(`StepResults`).

Kullanıcı tarafı — portal (bağlantı ekranı, `Idempotency-Key`), ops-api (operatör onayı), katalog yenileyici şuna
dayanır:
- başvuru açılışı bekler: sunucu bağlantı kimliğiyle kurulur, kurum sırrı geçide çözülerek gider ve satırda kalmaz
  (`ready`); süre dolarsa `provisioning` döner; aynı anahtar → aynı bağlantı, aynı anahtar başka istekle
  `idempotency_key_reused`; katalogdaki kurum içi kart hemen
  onaylı, özel adres `pending`;
- açılış başarısızsa (kimlik reddi) satır silinir, hata istemciye (`mcp_auth_failed` 502), anahtar serbest kalır;
- aynı ad `mcp_connection_exists` 409; bilinmeyen kart `not_found` 404, bağlanamayan kart `mcp_not_connectable` 409,
  eksik belirteç `validation_error` 422; geliştirme kartı yalnızca geliştirme ana makinesi tanımlıysa görünür;
- onaysız bağlantıda araç listesi boş ve araç açmak `mcp_not_approved` 409; okuma listesinde yazma aracı
  `mcp_write_tool_blocked` 422; araç değişikliği takım iznini kuyruğa koyar; operatör onayı katalogu kaydeder, red
  sunucuyu siler, ikinci inceleme `mcp_already_reviewed` 409; silme sunucuyu ve kaydı kaldırır, izni kuyruğa koyar;
- REST / kullanıcı kipi bağlantının kimliği bu servisten değişmez (409); başka kurumun bağlantısı `not_found` 404;
- kullanır grupları biçim ve sayıyla (`validation_error` 422), değişince denetim kaydı (eski ve yeni), yönetim
  `connections.manage` ister (403).
"""
from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from modules.connections.contract import (
    TEAM_SYNC_WORKFLOW,
    CatalogServer,
    ConnectionAccess,
    McpConnections,
)
from modules.connections.services.connection_access import ConnectionAccessService
from modules.connections.services.mcp_service import McpService
from modules.connections.services.provisioning import ConnectionProvisioning
from tests.contracts.connections.fakes import FakeMcpGateway, FakeResolver, run_provision
from tests.contracts.connections.support import BOX, StepResults, audited, code, made

CARD = CatalogServer("ik-katalog", "İK sistemi", "Firma", "ik", "on-prem", False, True, "bearer", "Kurum içi İK")
CLOSED = replace(CARD, slug="yakinda", connectable=False)
DEMO = replace(CARD, slug="demo", url="http://mcp-demo:8000/mcp", dev_only=True)
CATALOG = {c.slug: c for c in (CARD, CLOSED, DEMO)}


def build(side, gateway: FakeMcpGateway) -> tuple[McpService, StepResults]:
    provisioning = ConnectionProvisioning(side.scope, gateway, CATALOG, BOX, None)
    results = StepResults(side, provisioning)
    return McpService(side.scope, gateway, FakeResolver(), CATALOG, frozenset(), None, BOX, "", results), results


def _connect(svc: McpService, actor, name: str, **kw):
    fields = {"catalog_slug": None, "url": "https://mcp.firma.example.com/mcp", "auth": "bearer",
              "secret": " gizli-belirtec \n", "user_id": None} | kw
    return svc.connect(actor, name=name, **fields)


async def test_connect_waits_for_provisioning(scope):
    owner, gw = scope.actor(), FakeMcpGateway()
    svc, _ = build(scope, gw)
    s: McpConnections = svc
    key, name = f"k-{uuid4().hex}", f"Özel {uuid4().hex[:8]}"
    async with made(scope) as m:
        c = await _connect(svc, owner, name, idempotency_key=key)
        m.track(scope.acme, c.id)
        assert (c.provision_status, c.status, c.server_id, c.catalog_slug) == ("ready", "pending", str(c.id), None)
        assert gw.servers[str(c.id)] | {"name": None} == {"name": None, "url": c.url, "auth": "bearer",
                                                           "secret": "gizli-belirtec"}   # çözüldü, kırpıldı
        async with scope.scope(scope.acme) as uow:
            assert await uow.mcp.provision_secret(c.id) == ("bearer", None)          # satırda sır kalmadı
        actions = await audited(scope, scope.acme, str(c.id))
        assert actions[0][0] == "mcp.requested" and "gizli" not in str(actions)

        assert (await _connect(svc, owner, name, idempotency_key=key)).id == c.id     # aynı anahtar
        assert list(gw.servers) == [str(c.id)]
        with pytest.raises(AppError) as e:                                               # aynı anahtar, başka istek
            await _connect(svc, owner, name, idempotency_key=key, url="https://baska.example.com/mcp")
        assert code(e) == ("idempotency_key_reused", 422)
        with pytest.raises(AppError) as e:
            await _connect(svc, owner, name)
        assert code(e) == ("mcp_connection_exists", 409)
        assert c.id in {x.id for x in await s.list(owner)}
        assert c.id not in {x.id for x in await s.list(scope.actor(scope.globex))}


async def test_catalog_card_failure_and_pending(scope):
    owner, gw = scope.actor(), FakeMcpGateway()
    svc, results = build(scope, gw)
    s: McpConnections = svc
    assert {c.slug for c in s.catalog()} == {"ik-katalog", "yakinda"}                  # geliştirme kartı gizli
    async with made(scope) as m:
        card = await _connect(svc, owner, f"Katalog {uuid4().hex[:8]}", catalog_slug="ik-katalog")
        m.track(scope.acme, card.id)
        assert (card.status, card.catalog_slug, card.provision_status) == ("approved", "ik-katalog", "ready")
        async with scope.scope(scope.acme) as uow:
            assert [t.name for t in await uow.mcp.catalog(card.id)] == ["izin_bakiyesi", "izin_talebi_olustur"]

        gw.auth_failed, key, name = True, f"k-{uuid4().hex}", f"Reddedilen {uuid4().hex[:8]}"
        with pytest.raises(AppError) as e:
            await _connect(svc, owner, name, idempotency_key=key)
        assert code(e) == ("mcp_auth_failed", 502)
        assert name not in {x.name for x in await s.list(owner)} and len(gw.servers) == 1   # telafi: sunucu silindi
        gw.auth_failed = False
        again = await _connect(svc, owner, name, idempotency_key=key)                    # ad ve anahtar serbest
        m.track(scope.acme, again.id)
        assert again.provision_status == "ready"

        results.pending = True                                                           # süre doldu
        waiting = await _connect(svc, owner, f"Bekleyen {uuid4().hex[:8]}")
        m.track(scope.acme, waiting.id)
        assert waiting.provision_status == "provisioning" and str(waiting.id) not in gw.servers
        provisioning = ConnectionProvisioning(scope.scope, gw, CATALOG, BOX, None)
        assert await run_provision(provisioning, str(scope.acme), str(waiting.id)) == "ready"
        assert [x.provision_status for x in await s.list(owner) if x.id == waiting.id] == ["ready"]

        for kw, expected in (({"catalog_slug": "yok"}, ("not_found", 404)),
                             ({"catalog_slug": "yakinda"}, ("mcp_not_connectable", 409)),
                             ({"secret": None}, ("validation_error", 422)),
                             ({"auth": "basic", "secret": "eksik"}, ("validation_error", 422))):
            with pytest.raises(AppError) as e:
                await _connect(svc, owner, f"Hatalı {uuid4().hex[:8]}", **kw)
            assert code(e) == expected
        with pytest.raises(AppError) as e:
            await _connect(svc, scope.actor(role=Role.MEMBER, subject="kc-uye"), "Üye bağlantısı")
        assert code(e) == ("forbidden", 403)


async def test_tools_context_and_credentials(scope):
    owner, gw = scope.actor(), FakeMcpGateway()
    svc, _ = build(scope, gw)
    s: McpConnections = svc
    async with made(scope) as m:
        c = await m.new()
        pending = await m.new(approved=False)
        gw.servers[str(c.id)] = {"name": c.server_name, "url": c.url, "auth": "bearer", "secret": "eski"}

        assert await s.tools(owner, pending.id) == (pending, [])
        with pytest.raises(AppError) as e:
            await s.set_tools(owner, pending.id, ["izin_bakiyesi"])
        assert code(e) == ("mcp_not_approved", 409)
        connection, listed = await s.tools(owner, c.id)
        assert connection.id == c.id and [t.name for t in listed] == ["izin_bakiyesi", "izin_talebi_olustur"]

        before = len(scope.queued(TEAM_SYNC_WORKFLOW))
        updated = await s.set_tools(owner, c.id, ["izin_bakiyesi"], ["izin_talebi_olustur"])
        assert (updated.enabled_tools, updated.write_tools) == (("izin_bakiyesi",), ("izin_talebi_olustur",))
        assert scope.queued(TEAM_SYNC_WORKFLOW)[before:] == [(str(scope.acme),)]              # izin iş akışıyla
        with pytest.raises(AppError) as e:
            await s.set_tools(owner, c.id, ["izin_talebi_olustur"])
        assert code(e) == ("mcp_write_tool_blocked", 422)

        assert (await s.set_context(owner, c.id, "  Site:   merkez ")).context == "Site: merkez"
        assert (await s.update_credentials(owner, c.id, "bearer", " yeni ")).context == "Site: merkez"
        assert gw.servers[str(c.id)]["secret"] == "yeni"
        assert [a for a, _ in await audited(scope, scope.acme, str(c.id))] == [
            "mcp.tools_updated", "mcp.write_tools_changed", "mcp.context_updated", "mcp.credentials_updated"]

        api = await m.new(kind="api")
        user = await m.new(identity_mode="user")
        for target in (api, user):
            with pytest.raises(AppError) as e:
                await s.update_credentials(owner, target.id, "bearer", "x")
            assert code(e) == ("mcp_identity_mode_mismatch", 409)
        globex = scope.actor(scope.globex)
        for call in (lambda: s.tools(globex, c.id), lambda: s.set_context(globex, c.id, None),
                     lambda: s.set_tools(globex, c.id, []), lambda: s.delete(globex, c.id)):
            with pytest.raises(AppError) as e:
                await call()
            assert code(e) == ("not_found", 404)


async def test_review_refresh_and_delete(scope):
    owner, gw = scope.actor(), FakeMcpGateway()
    svc, _ = build(scope, gw)
    s: McpConnections = svc
    async with made(scope) as m:
        approve, reject = await m.new(approved=False), await m.new(approved=False)
        gw.servers[str(reject.id)] = {"name": reject.server_name}
        reviewed = await s.review(scope.acme, approve.id, approve=True, actor="operator", note="uygun")
        assert (reviewed.status, reviewed.review_note) == ("approved", "uygun")
        async with scope.scope(scope.acme) as uow:
            assert len(await uow.mcp.catalog(approve.id)) == 2                            # onay = ulaşılabilir
        assert (await s.review(scope.acme, reject.id, approve=False, actor="operator")).status == "rejected"
        assert str(reject.id) not in gw.servers
        with pytest.raises(AppError) as e:
            await s.review(scope.acme, approve.id, approve=False, actor="operator")
        assert code(e) == ("mcp_already_reviewed", 409)
        with pytest.raises(AppError) as e:
            await s.review(scope.globex, approve.id, approve=True, actor="operator")
        assert code(e) == ("not_found", 404)

        stale = await m.new()                                                              # katalogu hiç okunmadı
        ok, _failed = await s.refresh_catalog(scope.acme)
        async with scope.scope(scope.acme) as uow:
            assert ok >= 1 and len(await uow.mcp.catalog(stale.id)) == 2
        unreachable = await m.new()
        gw.unreachable = True
        ok, failed = await s.refresh_catalog(scope.acme)
        async with scope.scope(scope.acme) as uow:
            assert failed >= 1 and await uow.mcp.catalog(unreachable.id) == []           # eski hâli kalır
        gw.unreachable = False

        gw.servers[str(approve.id)] = {"name": approve.server_name}
        before = len(scope.queued(TEAM_SYNC_WORKFLOW))
        await s.delete(owner, approve.id)
        assert str(approve.id) not in gw.servers and len(scope.queued(TEAM_SYNC_WORKFLOW)) == before + 1
        assert [a for a, _ in await audited(scope, scope.acme, str(approve.id))][-1] == "mcp.deleted"
        with pytest.raises(AppError) as e:
            await s.delete(owner, approve.id)
        assert code(e) == ("not_found", 404)


async def test_connection_access(scope):
    owner = scope.actor()
    svc: ConnectionAccess = ConnectionAccessService(scope.scope)
    async with made(scope) as m:
        c = await m.new()
        assert (await svc.set_access(owner, c.id, ["ik", "ik/bordro", "ik"])).allowed_groups == ("ik", "ik/bordro")
        assert (await svc.set_access(owner, c.id, ["ik", "ik/bordro"])).allowed_groups == ("ik", "ik/bordro")
        assert (await svc.set_access(owner, c.id, [])).allowed_groups == ()                  # boş = herkes
        assert [d for _, d in await audited(scope, scope.acme, str(c.id))] == [
            {"by": "kc-acme", "old_groups": [], "groups": ["ik", "ik/bordro"]},
            {"by": "kc-acme", "old_groups": ["ik", "ik/bordro"], "groups": []}]              # değişmeyen: kayıt yok
        for actor, groups, expected in ((owner, [f"g{i}" for i in range(21)], ("validation_error", 422)),
                                        (owner, ["Geçersiz Grup!"], ("validation_error", 422)),
                                        (scope.actor(role=Role.MEMBER, subject="kc-uye"), [], ("forbidden", 403)),
                                        (scope.actor(scope.globex), [], ("not_found", 404))):
            with pytest.raises(AppError) as e:
                await svc.set_access(actor, c.id, groups)
            assert code(e) == expected
        with pytest.raises(AppError) as e:
            await svc.set_access(owner, uuid4(), [])
        assert code(e) == ("not_found", 404)
