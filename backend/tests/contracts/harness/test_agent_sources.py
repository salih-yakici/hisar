"""harness `AgentSource` (ANAYASA §9 sözleşme testi; HS adım 4b, MP adım 4; DZ3 A1). İki kaynak uygulaması aynı
testten geçer: studio asistanı (`StudioAgentSource`; sahte katalogla `FakeAssistantCatalog` ve Postgres kataloğuyla
`PgAssistantCatalog`) ve pazaryerinden kurulu ajan (`MarketplaceAgentSource`; agent-service'in bileşimiyle aynı:
`InstalledAgentDirectory(PgMarketplaceStore, PgTenantLimits)` + gerçek `SealedBoxOpener`). Hepsi CI'da.

Kullanıcı tarafı — kayıt defteri (`AgentSources`) ve Agent Protocol uçları (`/assistants/search`, `/count`, ajan kartı,
koşu çözümü) şuna dayanır:
- `search` kiracının katalogdaki ajanları; `name` alt dize (büyük-küçük harf ve Türkçe İ / ı duyarsız), `sort`
  (`AGENT_SORTS`) artan / azalan, `limit` / `offset` sayfası; `count` aynı süzgeçle sayı;
- kart `<kaynak>:<kısa ad>` kimlikli, ad, açıklama, sürüm, saat dilimli zamanlar; `describe` aynı kartı verir;
  katalogda olmayan (studio: yayımsız; pazaryeri: gruba kısıtlı) listede ve kartta yok;
- `resolve(…, None)` çalışacak ajanı verir (kimlik, ad, tanım; mühürsüz kaynakta `sealed` yanlış);
- başka kurumun ya da olmayan kimlik: arama boş, sayı 0, kart ve çözüm None.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from hisar_core.db import tenant_session
from hisar_core.limits import Limit
from hisar_core.sealedbox import SealedBox, SealedBoxOpener, public_key_of
from modules.harness.contract import AgentSource
from modules.harness.services.agent_sources import MarketplaceAgentSource, StudioAgentSource
from modules.marketplace.adapters.pg_marketplace import PgMarketplaceStore
from modules.marketplace.services.catalog import InstalledAgentDirectory
from modules.platform.adapters.pg_limits import PgTenantLimits
from modules.studio.adapters.pg_assistant_catalog import PgAssistantCatalog
from modules.studio.adapters.pg_assistants import PgAssistantRepository
from modules.studio.contract import Definition
from tests.contracts.conftest import DEFAULTS
from tests.contracts.studio.fakes import FakeAssistantCatalog

SECRET = "s" * 40
NAMES = ("Alfa", "Beta", "Gama")          # Gama katalogda değil (studio: yayımsız; pazaryeri: gruba kısıtlı)


def _definition(name: str) -> Definition:
    return Definition("strong", f"{name} talimatı", ())


@dataclass
class Seeded:
    source: AgentSource
    acme: UUID
    globex: UUID
    token: str
    slugs: dict[str, str]
    descriptions: dict[str, str]
    version: int


async def _studio(sessions, acme, slugs, token) -> list[UUID]:
    ids = []
    for n in NAMES:
        async with tenant_session(sessions, acme) as s:      # ayrı işlemler: oluşturma zamanı ad sırasıyla
            repo = PgAssistantRepository(s, acme)
            aid = await repo.create(slugs[n], f"{n} İK {token}", f"{n} açıklaması", None, None, _definition(n), None)
            if n != "Gama":
                await repo.add_version(aid, _definition(n), (), {}, "a" * 64, "v1", "test", target="all")
            ids.append(aid)
    return ids


async def _marketplace(ops_engine, sessions, acme, slugs, token) -> list[str]:
    """hisar_ops: yayıncı + açık paketler (sürüm 2); acme kurulumları (Gama gruba kısıtlı)."""
    sealer, packages = SealedBox(public_key_of(SECRET)), []
    async with ops_engine.begin() as conn:
        pub = (await conn.execute(text("INSERT INTO publishers (slug, name, kind) VALUES (:s, 'Hisar', 'hisar') "
                                       "RETURNING id"), {"s": f"hisar-{token}"})).scalar_one()
        for n in NAMES:
            pkg_slug = f"pkg-{n.lower()}-{token}"
            pkg = (await conn.execute(text("INSERT INTO agent_packages (publisher_id, slug, kind) "
                                           "VALUES (:p, :s, 'open') RETURNING id"),
                                      {"p": pub, "s": pkg_slug})).scalar_one()
            content = json.dumps({"definition": _definition(n).to_dict()}).encode()
            await conn.execute(text("""
                INSERT INTO package_versions (package_id, version, name, description, sealed_content, content_digest,
                                              published_by)
                VALUES (:p, 2, :n, :d, :c, :h, 'ops:test')"""),
                {"p": pkg, "n": f"{n} İK {token}", "d": f"{n} açıklaması", "c": sealer.seal(content, f"{pkg_slug}:2"),
                 "h": hashlib.sha256(content + token.encode()).hexdigest()})
            packages.append(pkg)
    for n, pkg in zip(NAMES, packages, strict=True):
        async with tenant_session(sessions, acme) as s:
            await s.execute(text("""
                INSERT INTO installations (tenant_id, slug, package_id, version, config, installed_by, allowed_groups)
                VALUES (:t, :s, :p, 2, '{}', 'kc-acme', :g)"""),
                {"t": acme, "s": slugs[n], "p": pkg, "g": ["ik"] if n == "Gama" else []})
    return [slugs[n] for n in NAMES]


@pytest.fixture(params=["studio-sahte", "studio", "pazaryeri"])
async def seeded(request, tenants, app_sessions, ops_engine):
    acme, globex = tenants["acme"]["tenant"], tenants["globex"]["tenant"]
    token = uuid4().hex[:6]
    slugs = {n: f"{n.lower()}-{token}" for n in NAMES}
    descriptions = {n: f"{n} açıklaması" for n in NAMES}
    if request.param == "studio-sahte":
        catalog = FakeAssistantCatalog()
        for n in NAMES:
            published = n != "Gama"
            catalog.add(acme, slugs[n], f"{n} İK {token}", _definition(n),
                        versions={1: (_definition(n), (), {})} if published else {},
                        published=1 if published else None, description=descriptions[n])
        yield Seeded(StudioAgentSource(catalog), acme, globex, token, slugs, descriptions, 1)
        return
    if request.param == "studio":
        ids = await _studio(app_sessions, acme, slugs, token)
        yield Seeded(StudioAgentSource(PgAssistantCatalog(app_sessions)), acme, globex, token, slugs, descriptions, 1)
        async with tenant_session(app_sessions, acme) as s:
            for aid in ids:
                await PgAssistantRepository(s, acme).delete(aid)
        return
    installed = await _marketplace(ops_engine, app_sessions, acme, slugs, token)
    opener = SealedBoxOpener(SECRET)
    directory = InstalledAgentDirectory(PgMarketplaceStore(app_sessions),
                                        PgTenantLimits(app_sessions, {**DEFAULTS, Limit.MARKETPLACE_ENABLED: 1}))
    yield Seeded(MarketplaceAgentSource(directory, opener.open, {}, opener.mark), acme, globex, token, slugs,
                 descriptions, 2)
    async with tenant_session(app_sessions, acme) as s:      # paket kataloğu operatörün; kurulumlar silinir
        await s.execute(text("DELETE FROM installations WHERE tenant_id = :t AND slug = ANY(:s)"),
                        {"t": acme, "s": installed})


def _ids(cards, prefix: str) -> list[str]:
    return [c.assistant_id.removeprefix(f"{prefix}:") for c in cards]


async def test_search_count_and_cards(seeded):
    s: AgentSource = seeded.source
    p, t, token, slugs = s.prefix, seeded.acme, seeded.token, seeded.slugs
    alfa, beta = slugs["Alfa"], slugs["Beta"]

    async def search(**kw):
        args = {"name": token, "sort": "name", "descending": False, "limit": 10, "offset": 0} | kw
        return await s.search(t, **args)

    cards = await search()
    assert _ids(cards, p) == [alfa, beta]                                  # katalog dışı (Gama) yok
    card = cards[0]
    assert (card.assistant_id, card.name, card.description, card.version) == (
        f"{p}:{alfa}", f"Alfa İK {token}", "Alfa açıklaması", seeded.version)
    assert card.created_at.tzinfo is not None and card.updated_at.tzinfo is not None
    assert _ids(await search(descending=True), p) == [beta, alfa]
    assert _ids(await search(sort="created_at"), p) == [alfa, beta]
    assert _ids(await search(sort="updated_at", descending=True), p) == [beta, alfa]
    assert _ids(await search(limit=1, offset=1), p) == [beta]
    assert _ids(await search(name=f"alfa ik {token.upper()}"), p) == [alfa]     # Türkçe İ, büyük-küçük harf
    assert await s.count(t, token) == 2 and await s.count(t, f"ık {token}") == 2
    assert await s.count(t, f"BETA İK {token}") == 1

    assert await s.describe(t, alfa) == card
    for hidden in (slugs["Gama"], f"olmayan-{token}"):
        assert await s.describe(t, hidden) is None


async def test_resolve(seeded):
    s: AgentSource = seeded.source
    p, t, alfa = s.prefix, seeded.acme, seeded.slugs["Alfa"]
    got = await s.resolve(t, alfa, None)
    assert (got.assistant_id, got.name, got.version, got.sealed) == (f"{p}:{alfa}", f"Alfa İK {seeded.token}",
                                                                      None, False)
    assert got.definition.system_prompt == "Alfa talimatı" and got.definition.model == "strong"
    assert await s.resolve(t, f"olmayan-{seeded.token}", None) is None


async def test_other_tenant_sees_nothing(seeded):
    s: AgentSource = seeded.source
    g, token, alfa = seeded.globex, seeded.token, seeded.slugs["Alfa"]
    assert await s.search(g, name=token, sort="name", descending=False, limit=10, offset=0) == []
    assert await s.count(g, token) == 0
    assert await s.describe(g, alfa) is None and await s.resolve(g, alfa, None) is None
