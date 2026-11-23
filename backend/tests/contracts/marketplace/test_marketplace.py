"""marketplace `Catalog`, `Installations` ve `InstalledAgents` (ANAYASA §9 sözleşme testi; DZ3 A1). Gerçek
`MarketplaceService` ve `InstalledAgentDirectory` iki bileşimle aynı testten geçer (portal ve agent-service
bileşimleriyle aynı):
- sahte: `FakeMarketplaceStore` + `FakeMarketplaceLimits` + `PydanticContextValidator` (sahte `Library` /
  `ToolCatalog`);
- gerçek: `PgMarketplaceStore` (Postgres + RLS; kaldırma olayı ve erişim denetimi aynı işlemde) + `PgTenantLimits` +
  `PydanticContextValidator` (`PgLibrary`, `PgToolCatalog`); katalog `hisar_ops` ile yazılır.
Postgres'te her test kendi iki kurumuyla (support.py).

Kullanıcı tarafı — portalın Pazaryeri ekranı (katalog, kurulumlar) ve harness (`MarketplaceAgentSource`: Agent
Protocol araması, kurulu ajanın çözümü) şuna dayanır:
- pazaryeri kapalı kurumda katalog boş, kurulum uçları `not_found` 404, kurulu ajan yok sayılır;
- `public` paket herkese, `private` / `internal` yalnızca kitledeki kuruma; görünmeyen paket `not_found` 404 (varlık
  sızmaz); katalog ada göre, kartta son sürüm;
- kurulum son görünür sürümü kurar; kısa ad biçimi `validation_error` 422, kurumda tekil `installation_exists` 409,
  sınır `installation_limit_reached` 429, değerler şemayla ve kurumun kayıtlarıyla `config_invalid` 422;
- yapılandırma değerleri değiştirir (durum `active`); yükseltme son sürüme geçer, yeni şemaya uymayan değerde hiçbir şey
  değişmez; kaldırma olay yayımlar, ikinci kez `not_found`;
- erişim grupları tekilleşir (biçim dışı `validation_error` 422), değiştiyse denetime yazılır; gruba kısıtlı kurulu ajan aramada ve sayımda yok ama `get`
  ile çözülür;
- kurulu ajan araması ada göre (Türkçe büyük / küçük harf duyarsız), sıralı ve sayfalı; başka kurumun kurulumları hiçbir
  yüzde görünmez.
"""
from __future__ import annotations

import pytest

from hisar_core.errors import AppError
from modules.harness.contract import ConfigField, ConfigSchema
from modules.marketplace.contract import Catalog, InstallationRemoved, Installations, InstalledAgents
from tests.contracts.marketplace.support import market

SCHEMA = ConfigSchema((ConfigField("ton", "select", "Ton", required=True, options=("resmi", "samimi")),
                       ConfigField("arsiv", "collection", "Arşiv")))
STRICTER = ConfigSchema((ConfigField("ton", "select", "Ton", required=True, options=("kurumsal",)),))


@pytest.fixture(params=["sahte", "postgres"])
async def m(request, app_engine, owner_engine, ops_engine):
    async with market(request.param, app_engine, owner_engine, ops_engine, cap=3) as made:
        yield made


async def _fails(call, expected: tuple[str, int]) -> None:
    with pytest.raises(AppError) as e:
        await call
    assert (e.value.code, e.value.status) == expected


async def test_catalog_visibility(m):
    c: Catalog = m.service
    public = await m.publish("acik", 1, SCHEMA)
    await m.publish("acik", 2, STRICTER)                                         # kartta son sürüm
    private = await m.publish("ozel", 1, visibility="private")
    audience = await m.publish("kitle", 1, visibility="private", audience=(m.acme,))
    internal = await m.publish("ic", 1, visibility="internal", audience=(m.acme,))
    hidden = await m.publish("gizli", 1, visibility="internal")
    mine = [x for x in await c.list(m.acme) if x.slug.endswith(m.token)]
    assert [x.slug for x in mine] == [public, internal, audience]               # ada göre (Acik, Ic, Kitle)
    card = await c.get(m.acme, public)
    assert (card.version, card.config_schema, card.publisher, card.kind) == (2, STRICTER, "Hisar", "sealed")
    assert card.published_at is not None and card == mine[0]
    assert [x.slug for x in await c.list(m.globex) if x.slug.endswith(m.token)] == [public]
    for tenant, slug in ((m.acme, private), (m.acme, hidden), (m.globex, audience), (m.globex, internal),
                         (m.acme, f"yok-{m.token}")):
        await _fails(c.get(tenant, slug), ("not_found", 404))
    closed, _ = m.closed
    assert await closed.list(m.acme) == []
    await _fails(closed.get(m.acme, public), ("not_found", 404))


async def test_install_configure_upgrade_remove(m):
    s: Installations = m.service
    pkg = await m.publish("destek", 1, SCHEMA)
    hidden = await m.publish("gizli", 1, visibility="private")
    slug = f"destek-{m.token}"
    await _fails(s.install(m.acme, pkg, "Kötü Ad", {"ton": "resmi"}, "kc-acme"), ("validation_error", 422))
    await _fails(s.install(m.acme, hidden, slug, {"ton": "resmi"}, "kc-acme"), ("not_found", 404))
    await _fails(s.install(m.acme, pkg, slug, {"ton": "kaba"}, "kc-acme"), ("config_invalid", 422))
    await _fails(s.install(m.acme, pkg, slug, {"ton": "resmi", "arsiv": str(m.foreign_collection)}, "kc-acme"),
                 ("config_invalid", 422))                                       # başka kurumun koleksiyonu
    made = await s.install(m.acme, pkg, slug, {"ton": "resmi", "arsiv": str(m.collection)}, "kc-acme")
    assert (made.slug, made.package, made.version, made.status, made.installed_by, made.allowed_groups) == (
        slug, pkg, 1, "active", "kc-acme", ())
    assert made.config == {"ton": "resmi", "arsiv": str(m.collection)} and made.created_at is not None
    await _fails(s.install(m.acme, pkg, slug, {"ton": "resmi"}, "kc-acme"), ("installation_exists", 409))
    other = await s.install(m.globex, pkg, slug, {"ton": "samimi"}, "kc-globex")   # kısa ad kurum başına
    second = await s.install(m.acme, pkg, f"a-{slug}", {"ton": "samimi"}, "kc-acme")
    third = await s.install(m.acme, pkg, f"b-{slug}", {"ton": "samimi"}, "kc-acme")
    await _fails(s.install(m.acme, pkg, f"c-{slug}", {"ton": "resmi"}, "kc-acme"),
                 ("installation_limit_reached", 429))                           # sınır 3
    assert [i.slug for i in await s.installations(m.acme)] == [second.slug, third.slug, slug]   # kısa ada göre
    assert [i.id for i in await s.installations(m.globex)] == [other.id]
    assert (await s.installation(m.acme, slug)).id == made.id
    await _fails(s.installation(m.globex, second.slug), ("not_found", 404))

    configured = await s.configure(m.acme, slug, {"ton": "samimi"})
    assert (configured.config, configured.status) == ({"ton": "samimi", "arsiv": None}, "active")
    assert configured.updated_at >= made.updated_at
    await _fails(s.configure(m.acme, slug, {"ton": "kaba"}), ("config_invalid", 422))
    await _fails(s.configure(m.acme, f"yok-{m.token}", {"ton": "resmi"}), ("not_found", 404))
    assert (await s.upgrade(m.acme, slug)).version == 1                         # güncel: değişiklik yok
    await m.publish("destek", 2, STRICTER)
    await _fails(s.upgrade(m.acme, slug), ("config_invalid", 422))
    assert (await s.installation(m.acme, slug)).version == 1                    # eski sürüm sürer
    upgraded = await s.upgrade(m.acme, slug, {"ton": "kurumsal"})
    assert (upgraded.version, upgraded.config) == (2, {"ton": "kurumsal"})

    await s.remove(m.acme, slug)
    await _fails(s.remove(m.acme, slug), ("not_found", 404))
    await _fails(s.installation(m.acme, slug), ("not_found", 404))
    assert [(e.tenant_id, e.installation_id, e.slug) for e in m.events if isinstance(e, InstallationRemoved)] == [
        (m.acme, made.id, slug)]
    assert (await s.installation(m.globex, slug)).id == other.id                # başka kurumunki kalır

    closed, _ = m.closed
    for call in (closed.installations(m.acme), closed.installation(m.acme, second.slug),
                 closed.install(m.acme, pkg, f"d-{slug}", {"ton": "resmi"}, "kc-acme"),
                 closed.configure(m.acme, second.slug, {"ton": "resmi"}), closed.upgrade(m.acme, second.slug),
                 closed.remove(m.acme, second.slug), closed.set_access(m.acme, second.slug, ["ik"], "kc-acme")):
        await _fails(call, ("not_found", 404))


async def test_access_and_installed_agents(m):
    s: Installations = m.service
    d: InstalledAgents = m.agents
    pkg = await m.publish("destek", 1, SCHEMA, kind="open", hide_tools=True, sealed="mühür-1")
    names = {n: (await s.install(m.acme, pkg, f"{n}-{m.token}", {"ton": "resmi"}, "kc-acme")).slug
             for n in ("alfa", "beta")}
    await m.publish("ikinci", 1, SCHEMA)
    gama = await s.install(m.acme, f"ikinci-{m.token}", f"gama-{m.token}", {"ton": "resmi"}, "kc-acme")

    restricted = await s.set_access(m.acme, names["beta"], ["ik", "satis", "ik"], "kc-acme")
    assert restricted.allowed_groups == ("ik", "satis")                          # tekilleşir
    await _fails(s.set_access(m.acme, names["beta"], ["/ik/"], "kc-acme"), ("validation_error", 422))
    await s.set_access(m.acme, names["beta"], ["ik", "satis"], "kc-acme")       # aynı: denetime yazılmaz
    assert await m.audit(m.acme) == [("installation.access", {"by": "kc-acme", "old_groups": [],
                                                              "groups": ["ik", "satis"]})]
    await _fails(s.set_access(m.acme, f"yok-{m.token}", ["ik"], "kc-acme"), ("not_found", 404))
    await _fails(s.set_access(m.globex, names["alfa"], ["ik"], "kc-acme"), ("not_found", 404))

    async def search(**kw):
        args = {"name": m.token, "sort": "name", "descending": False, "limit": 10, "offset": 0} | kw
        return [a.slug for a in await d.search(m.acme, **args)]
    alfa = names["alfa"]
    # ikisi aynı ad (paket "Destek <belirteç>"): ikincil sıra kısa ad; gruba kısıtlı beta yok
    assert await search() == [alfa, gama.slug]
    assert await search(descending=True) == [gama.slug, alfa]
    assert await search(sort="created_at", descending=True) == [gama.slug, alfa]
    assert await search(limit=1, offset=1) == [gama.slug]
    assert await search(name=f"İKİNCİ {m.token.upper()}") == [gama.slug]           # Türkçe İ / ı
    assert await d.count(m.acme, m.token) == 2 and await d.count(m.acme, f"ikinci {m.token}") == 1
    assert await d.count(m.acme, f"yok-{m.token}") == 0
    agent = await d.get(m.acme, alfa)
    assert (agent.slug, agent.name, agent.package, agent.version, agent.kind, agent.hide_tools, agent.status,
            agent.config_schema, agent.sealed_content, agent.seal_context) == (
        alfa, f"Destek {m.token}", pkg, 1, "open", True, "active", SCHEMA, "mühür-1", f"{pkg}:1")
    assert dict(agent.config) == {"ton": "resmi", "arsiv": None}
    assert (await d.get(m.acme, names["beta"])).allowed_groups == ("ik", "satis")     # get gruplu olanı da verir
    assert await d.get(m.acme, f"yok-{m.token}") is None
    assert await d.get(m.globex, alfa) is None
    assert await d.search(m.globex, name=m.token, sort="name", descending=False, limit=10, offset=0) == []
    _, closed = m.closed
    assert await closed.search(m.acme, name=None, sort="name", descending=False, limit=10, offset=0) == []
    assert await closed.count(m.acme, None) == 0 and await closed.get(m.acme, alfa) is None
