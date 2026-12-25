"""connections `ApiOperations` (ANAYASA §9 sözleşme testi; ARC, ADR-051 eki): REST bağlantısının uçlarını ekleme,
düzenleme, silme; aynı gerçek servis sahte kapsama ve Postgres'e (RLS) karşı. Araç açma (`McpConnections.set_tools`)
ve kural deposu gerçek.

Kullanıcı tarafı — portalın uç formu şuna dayanır:
- yeni uç kapalı eklenir, katalogda görünür; kullanılan ya da bırakılmış ad istenirse sunucu ekli ad verir;
- anlam değişince uç yeni ad alır, iki listeden ve takım izninden düşer; eski ad hiçbir yolla dönmez (açma isteği 409);
- `auto` kuralı kapanır, `deny` / `approve` / `second` yeni ada taşınır, `allow` kalır; hepsi yanıtta ve denetim
  kaydında;
- yalnız açıklama / örnek değişince ad, açıklık ve kataloğun gömmesi korunur;
- örnek değer yalnızca `connections.manage`'a; katalogda ve denetim kaydında yok; yönetim izinsizde 403, başka kurumda 404.
"""
from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Role
from hisar_core.limits import Limit
from modules.connections.contract import (
    TEAM_SYNC_WORKFLOW,
    ApiOperations,
    ApiSource,
    Health,
    HealthStatus,
    ToolRule,
)
from modules.connections.domain.api_tools import manual_operation
from modules.connections.services.api_connections_service import ApiConnectionsService
from modules.connections.services.api_operations_service import ApiOperationsService
from modules.connections.services.mcp_service import McpService
from modules.connections.services.provisioning import ConnectionProvisioning
from tests.contracts.connections.fakes import FakeApiBridge, FakeMcpGateway, FakeResolver
from tests.contracts.connections.support import BOX, StepResults, audited, code, made

DESC = "Personel adına izin talebi oluşturur; gün sayısı ve personel numarası."
READ = {"method": "get", "path": "/izin", "name": "izin", "description": DESC,
        "params": [{"name": "no", "in": "query", "example": "GIZLI-ORNEK"}]}
WRITE = {"method": "post", "path": "/talepler", "name": "talep_ac", "description": DESC,
         "body": {"type": "object", "properties": {"gun": {"type": "integer"}}}}


def services(side) -> tuple[ApiOperationsService, McpService, ApiConnectionsService, FakeMcpGateway]:
    gw = FakeMcpGateway()
    gw.unreachable = True                              # REST'te araçlar geçitten okunmaz
    provisioning = ConnectionProvisioning(side.scope, gw, {}, BOX, FakeApiBridge())
    api = ApiConnectionsService(side.scope, FakeApiBridge(), FakeResolver(), BOX, StepResults(side, provisioning),
                                None)
    return ApiOperationsService(side.scope), McpService(side.scope, gw, FakeResolver(), {}), api, gw


async def rest(side, m, *raw):
    c = await m.new(kind="api")
    async with side.scope(side.acme) as uow:
        await uow.api_connections.create(c.id, "none", None, None, "manual", None, None,
                                         [manual_operation(r) for r in raw])
    return c


async def state(side, connection_id):
    async with side.scope(side.acme) as uow:
        c = await uow.mcp.get(connection_id)
        return c.enabled_tools, c.write_tools, [t.name for t in await uow.mcp.catalog(connection_id)]


async def test_repeated_add_returns_the_first(scope):
    """Aynı anahtar ikinci uç açmaz; reddedilen ekleme anahtarı bırakmaz (tek işlem)."""
    svc, _, _, _ = services(scope)
    owner, key = scope.actor(), f"k-{uuid4().hex}"
    async with made(scope) as m:
        c = await rest(scope, m, READ)
        for connection_id in (uuid4(), c.id, c.id):
            try:
                saved = await svc.add(owner, connection_id, READ, key)
            except AppError as e:
                assert (e.code, connection_id == c.id) == ("not_found", False)
            else:
                assert (saved.operation.name, saved.renamed_from) == ("izin_2", "izin")
        async with scope.scope(scope.acme) as uow:
            assert [o.name for o in await uow.api_connections.operations(c.id)] == ["izin", "izin_2"]
        with pytest.raises(AppError) as e:
            await svc.add(owner, c.id, WRITE, key)
        assert code(e) == ("idempotency_key_reused", 422)


async def test_added_closed_and_taken_names_get_a_suffix(scope):
    svc, mcp, _, _ = services(scope)
    ops: ApiOperations = svc
    owner = scope.actor()
    async with made(scope) as m:
        c = await rest(scope, m)                                                # uçsuz API
        saved = await ops.add(owner, c.id, READ)
        assert (saved.operation.name, saved.renamed_from, saved.rules, saved.health) == ("izin", None, (), Health())
        assert await state(scope, c.id) == ((), (), ["izin"])                      # kapalı, katalogda
        again = await ops.add(owner, c.id, READ)                                 # yaşayan ad
        assert (again.operation.name, again.renamed_from) == ("izin_2", "izin")
        assert (await ops.delete(owner, c.id, "izin")).name == "izin"
        assert (await ops.add(owner, c.id, READ)).operation.name == "izin_3"        # silinen ad verilmez
        _, listed = await mcp.tools(owner, c.id)                                   # geçit kapalıyken de
        assert [t.name for t in listed] == ["izin_2", "izin_3"]
        actions = await audited(scope, scope.acme, str(c.id))
        assert [a for a, _ in actions] == ["mcp.operation_added", "mcp.operation_added", "mcp.operation_deleted",
                                          "mcp.operation_added"]
        assert "GIZLI" not in str(actions) and "/izin" not in str(actions)


@pytest.mark.parametrize("change", [{"path": "/baska"}, {"method": "put"}, {"kind": "destructive"},
                                    {"body": {"type": "object"}},
                                    {"params": [{"name": "acil", "in": "query", "type": "boolean"}]}])
async def test_changed_meaning_closes_and_renames(scope, change):
    ops, mcp, _, _ = services(scope)
    owner = scope.actor()
    async with made(scope) as m:
        c = await rest(scope, m, READ, WRITE)
        await mcp.set_tools(owner, c.id, ["izin"], ["talep_ac"])
        rules = {}
        async with scope.scope(scope.acme) as uow:
            for effect, enabled in (("auto", True), ("deny", False), ("approve", True), ("allow", True)):
                rules[effect] = await uow.tool_rules.create(ToolRule(None, effect, c.slug, "talep_ac", (), effect,
                                                                     enabled=enabled), c.id, "kc-acme")
        before = len(scope.queued(TEAM_SYNC_WORKFLOW))
        saved = await ops.update(owner, c.id, "talep_ac", {**WRITE, **change})
        assert (saved.operation.name, saved.renamed_from) == ("talep_ac_2", "talep_ac")
        assert {r.effect: r.outcome for r in saved.rules} == {"auto": "disabled", "deny": "moved",
                                                               "approve": "moved", "allow": "unmatched"}
        assert await state(scope, c.id) == (("izin",), (), ["izin", "talep_ac_2"])
        assert len(scope.queued(TEAM_SYNC_WORKFLOW)) == before + 1                    # izin iş akışıyla kalkar
        async with scope.scope(scope.acme) as uow:
            got = {e: await uow.tool_rules.get(i) for e, i in rules.items()}
        assert {e: (r.tool, r.enabled) for e, r in got.items()} == {
            "auto": ("talep_ac", False), "deny": ("talep_ac_2", False), "approve": ("talep_ac_2", True),
            "allow": ("talep_ac", True)}
        assert (await audited(scope, scope.acme, str(rules["auto"])))[-1][0] == "tool_rule.disabled"
        assert (await audited(scope, scope.acme, str(rules["deny"])))[-1][0] == "tool_rule.moved"

        with pytest.raises(AppError) as e:                                            # eski ad açılamaz
            await mcp.set_tools(owner, c.id, ["izin"], ["talep_ac"])
        assert code(e) == ("change_request_stale", 409)
        if change != {"kind": "destructive"}:
            await mcp.set_tools(owner, c.id, ["izin"], ["talep_ac_2"])                # yeniden açma auto'yu diriltmez
            async with scope.scope(scope.acme) as uow:
                assert (await uow.tool_rules.get(rules["auto"])).enabled is False
        third = await ops.update(owner, c.id, "talep_ac_2", {**WRITE, "path": "/ucuncu"})
        assert third.operation.name == "talep_ac_3"


async def test_description_and_example_keep_the_name(scope):
    ops, mcp, _, _ = services(scope)
    owner = scope.actor()
    async with made(scope) as m:
        c = await rest(scope, m, READ, WRITE)
        await mcp.set_tools(owner, c.id, ["izin"], ["talep_ac"])
        async with scope.scope(scope.acme) as uow:
            before = {t.name: t.schema_hash for t in await uow.mcp.catalog(c.id)}
            seen = (await uow.api_connections.operations(c.id))[0]
            await uow.api_connections.record_health(c.id, seen, Health(HealthStatus.OK, None, 9), every_s=0)
        example = {**READ, "params": [{"name": "no", "in": "query", "example": "BASKA"}]}
        saved = await ops.update(owner, c.id, "izin", example)
        assert (saved.operation.name, saved.renamed_from, saved.health.status) == ("izin", None, "ok")
        async with scope.scope(scope.acme) as uow:
            assert {t.name: t.schema_hash for t in await uow.mcp.catalog(c.id)} == before     # A-T5: gömme aynı
        await ops.update(owner, c.id, "talep_ac", {**WRITE, "description": DESC + " Yeni."})
        assert await state(scope, c.id) == (("izin",), ("talep_ac",), ["izin", "talep_ac"])
        async with scope.scope(scope.acme) as uow:
            assert {t.name: t.schema_hash for t in await uow.mcp.catalog(c.id)} != before

        # Okuma ucunda parametre: ad kalır, durum sıfırlanır; kaldırılan alana bakan kural uyarılır (G-K10)
        async with scope.scope(scope.acme) as uow:
            from modules.connections.contract import Condition
            await uow.tool_rules.create(ToolRule(None, "No kuralı", c.slug, "izin", (Condition("no", "exists"),),
                                                 "deny"), c.id, "kc-acme")
        saved = await ops.update(owner, c.id, "izin", {**READ, "params": []})
        assert (saved.operation.name, saved.health) == ("izin", Health())
        assert len(saved.warnings) == 1 and saved.warnings[0].startswith("No kuralı: ")
        assert (await state(scope, c.id))[0] == ("izin",)


async def test_access_limits_and_examples(scope):
    ops, mcp, api, _ = services(scope)
    owner = scope.actor()
    member, viewer = (scope.actor(role=Role.MEMBER, subject="kc-uye"),
                      replace(owner, permissions=frozenset({"connections.view"})))
    async with made(scope) as m:
        c = await rest(scope, m, READ, {**WRITE, "method": "delete", "name": "talep_sil"})
        other = await m.new()                                                             # MCP bağlantısı
        for actor, target, name, expected in (
                (member, c.id, "izin", ("forbidden", 403)), (viewer, c.id, "izin", ("forbidden", 403)),
                (scope.actor(scope.globex), c.id, "izin", ("not_found", 404)),
                (owner, other.id, "izin", ("not_found", 404)), (owner, c.id, "yok", ("not_found", 404))):
            calls = [lambda a=actor, t=target, n=name: ops.update(a, t, n, READ),
                     lambda a=actor, t=target, n=name: ops.delete(a, t, n)]
            if name != "yok":
                calls.append(lambda a=actor, t=target: ops.add(a, t, READ))
            for call in calls:
                with pytest.raises(AppError) as e:
                    await call()
                assert code(e) == expected
        with pytest.raises(AppError) as e:
            await mcp.set_tools(owner, c.id, [], ["talep_sil"])
        assert code(e) == ("mcp_destructive_tool_blocked", 422)

        def example(detail):
            return detail.operations[0].params[0].example
        assert example(await api.detail(owner, c.id)) == "GIZLI-ORNEK"
        assert example(await api.detail(viewer, c.id)) is None
        _, listed = await mcp.tools(owner, c.id)
        assert "GIZLI" not in str(listed)


async def test_count_limit(scope):
    ops, _, _, _ = services(scope)
    async with made(scope) as m:
        async with scope.scope(scope.acme) as uow:
            limit = (await uow.effective_limits())[Limit.API_OPERATIONS_PER_CONNECTION]
        c = await rest(scope, m, *({**READ, "name": f"uc_{i}"} for i in range(limit)))
        with pytest.raises(AppError) as e:
            await ops.add(scope.actor(), c.id, READ)
        assert code(e) == ("api_operation_limit_reached", 409)


async def test_connection_without_operations_is_approved(scope):
    ops, mcp, api, gw = services(scope)
    owner = scope.actor()
    gw.unreachable, gw.tools = False, []
    async with made(scope) as m:
        c = await api.connect(owner, name=f"Uçsuz {scope.kind}", base_url="https://ik.firma.com.tr/api", auth="none",
                              auth_name=None, secret=None, source=ApiSource("manual"), selected=None, kinds={},
                              context=None, user_id=None)
        m.track(scope.acme, c.id)
        assert (await ops.add(owner, c.id, READ)).operation.name == "izin"                 # onaydan önce de
        assert await state(scope, c.id) == ((), (), [])                                   # katalog onayla dolar
        assert (await mcp.review(scope.acme, c.id, approve=True, actor="op")).status == "approved"
        assert (await state(scope, c.id))[2] == ["izin"]
        assert (await mcp.set_tools(owner, c.id, ["izin"])).enabled_tools == ("izin",)
