"""connections `ToolCatalog` (ANAYASA §9 sözleşme testi; HS adım 4a). Aynı testler sahteye ve Postgres uygulamasına.

Kullanıcı tarafı — harness (araç sağlayıcı, anlamsal seçim, kurum kuralları) şuna dayanır:
- yalnızca onaylı bağlantılar döner; bilinmeyen ve onay bekleyen ad sessizce düşer;
- araç listesi yalnızca kurumun açtıklarıdır (okuma ya da onaylı yazma listesi), bağlantı ve ada göre sıralı;
  gömmesi olmayan araç da verilir (`embedded=False`) ama sıralamaya girmez;
- sıralama kosinüs benzerliğiyle azalan, en çok `limit` kadar;
- kurallar yalnızca etkin olanlar ve yalnızca istenen bağlantılarınkiler, kurumun sırasıyla;
- boş ad listesi her çağrıda boş sonuç; başka kiracının bağlantısı görünmez.
"""
import uuid
from dataclasses import replace

import pytest

from hisar_core.db import tenant_session
from modules.connections.adapters.pg_mcp import PgMcpRepository
from modules.connections.adapters.pg_tool_catalog import PgToolCatalog
from modules.connections.adapters.pg_tool_rules import PgToolRuleRepository
from modules.connections.contract import McpServer, McpTool, ToolCatalog, ToolRule
from modules.connections.workflows.tool_catalog import PgToolCatalogScope
from modules.platform.adapters.pg_audit import PgAuditLog
from tests.contracts.connections.fakes import FakeToolCatalog, _Connection

SCHEMA = {"type": "object", "properties": {"id": {"type": "string"}}}
TOOLS = {"oku_a": "Birinci kaydı okur", "oku_b": "İkinci kaydı okur", "yaz": "Kayıt yazar", "kapali": "Açılmamış"}
CONTEXT = "Site: merkez"


def _vec(i: int) -> list[float]:
    v = [0.0] * 1024
    v[i] = 1.0
    return v


EMBEDDED = {"oku_a": _vec(1), "oku_b": _vec(2), "kapali": _vec(3)}        # "yaz" gömülmemiş


@pytest.fixture(params=["sahte", "postgres"])
async def world(request, app_sessions, tenants):
    """acme: onaylı bağlantı (oku_a, oku_b okuma; yaz onaylı yazma; kapali açılmamış), onay bekleyen bağlantı (açık
    bir araçla), iki etkin ve bir kapalı kural. → (katalog, acme, globex, onaylı ad, bekleyen ad)"""
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    slug, pending = f"soz-{uuid.uuid4().hex[:6]}", f"bek-{uuid.uuid4().hex[:6]}"
    rules = [ToolRule(None, "Birinci", slug, "yaz", (), "approve"), ToolRule(None, "İkinci", slug, "*", (), "deny"),
             ToolRule(None, "Kapalı", slug, "*", (), "deny", enabled=False)]
    if request.param == "sahte":
        catalog = FakeToolCatalog()
        catalog.connections[(acme, slug)] = _Connection(
            "Sözleşme sistemi", f"h_{slug}", enabled=("oku_a", "oku_b"), write=("yaz",), context=CONTEXT,
            tools={n: (d, SCHEMA, EMBEDDED.get(n)) for n, d in TOOLS.items()})
        catalog.connections[(acme, pending)] = _Connection("Bekleyen", f"h_{pending}", approved=False,
                                                           enabled=("oku_c",), tools={"oku_c": ("Okur", SCHEMA, None)})
        catalog.rule_list = [(acme, ToolRule(uuid.uuid4(), r.name, r.connection, r.tool, (), r.effect,
                                             enabled=r.enabled, position=i)) for i, r in enumerate(rules)]
        yield catalog, acme, globex, slug, pending
        return
    async with tenant_session(app_sessions, acme) as s:
        repo = PgMcpRepository(s, acme)
        cid = await repo.create(slug, "Sözleşme sistemi", None, f"https://mcp.{slug}.example.com/", "on-prem",
                                f"h_{slug}", None, context=CONTEXT)
        await repo.set_status(cid, "approved", None)
        await repo.save_catalog(cid, [McpTool(n, None, d, n != "yaz", input_schema=SCHEMA) for n, d in TOOLS.items()])
        await repo.set_tools(cid, ("oku_a", "oku_b"), ("yaz",))
        pid = await repo.create(pending, "Bekleyen", None, f"https://mcp.{pending}.example.com/", "on-prem",
                                f"h_{pending}", None)
        await repo.save_catalog(pid, [McpTool("oku_c", None, "Okur", True, input_schema=SCHEMA)])
        await repo.set_tools(pid, ("oku_c",))
        for r in rules:
            await PgToolRuleRepository(s, acme).create(r, cid, "test")
    async with PgToolCatalogScope(app_sessions)(acme) as jobs:
        await jobs.set_tool_embeddings([(cid, n, v) for n, v in EMBEDDED.items()])
    yield PgToolCatalog(app_sessions, PgAuditLog), acme, globex, slug, pending
    async with tenant_session(app_sessions, acme) as s:          # araçlar ve kurallar bağlantıyla gider (modül içi FK)
        await PgMcpRepository(s, acme).delete(cid)
        await PgMcpRepository(s, acme).delete(pid)


async def test_only_approved_connections(world):
    catalog, acme, globex, slug, pending = world
    c: ToolCatalog = catalog
    got = await c.approved(acme, (slug, pending, "olmayan"))
    assert got[0].created_at is not None and got[0].created_at.tzinfo is not None       # aynı adla yeniden kurulan ayrılır
    assert [replace(s, created_at=None) for s in got] == [
        McpServer(slug, "Sözleşme sistemi", f"h_{slug}", ("yaz",), CONTEXT, None)]
    assert await c.approved(globex, (slug,)) == []
    assert await c.approved(acme, ()) == []


async def test_tools_are_the_opened_ones(world):
    catalog, acme, globex, slug, pending = world
    got = await catalog.tools(acme, (slug, pending))
    assert [(t.connection, t.name, t.embedded) for t in got] == [
        (slug, "oku_a", True), (slug, "oku_b", True), (slug, "yaz", False)]
    assert (got[0].description, got[0].input_schema) == (TOOLS["oku_a"], SCHEMA)
    assert await catalog.tools(globex, (slug,)) == []
    assert await catalog.tools(acme, ()) == []


async def test_rank_by_similarity_only_embedded_open_tools(world):
    catalog, acme, globex, slug, _pending = world
    ranked = await catalog.rank(acme, (slug,), _vec(2), 5)
    assert [r[:2] for r in ranked] == [(slug, "oku_b"), (slug, "oku_a")]
    assert ranked[0][2] > 0.99 and 0 <= ranked[1][2] < ranked[0][2]
    assert len(await catalog.rank(acme, (slug,), _vec(2), 1)) == 1
    assert await catalog.rank(globex, (slug,), _vec(2), 5) == []
    assert await catalog.rank(acme, (), _vec(2), 5) == []


async def test_rules_enabled_in_order_and_recordable(world):
    catalog, acme, globex, slug, _pending = world
    got = await catalog.rules(acme, (slug,))
    assert [(r.name, r.tool, r.effect, r.enabled) for r in got] == [
        ("Birinci", "yaz", "approve", True), ("İkinci", "*", "deny", True)]
    assert await catalog.rules(globex, (slug,)) == []
    assert await catalog.rules(acme, ()) == []
    await catalog.record_rule(acme, got[0].id, "yaz", "approve")      # kullanıcı: hata vermez, sonucu beklemez
