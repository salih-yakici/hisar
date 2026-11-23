"""marketplace sözleşmesinin sahteleri (ANAYASA §9): bellek içi, Postgres uygulamasının (`PgMarketplaceStore`, göç
0058) anlamıyla aynı — katalog operatörün (testte `publish`), kurulumlar kurum başına (RLS gibi), kitle yalnızca
kurumun kendisi için görünür."""
from __future__ import annotations

import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.harness.contract import ConfigSchema
from modules.marketplace.contract import Installation, InstallationRemoved, InstalledAgent, PackageCard
from modules.marketplace.ports import CatalogRow


def _stored(config) -> dict:
    """jsonb gidiş-dönüşü (`json.dumps(default=str)`): kimlik ve tarih metin olarak geri okunur."""
    return json.loads(json.dumps(dict(config), ensure_ascii=False, default=str))


_SORT = {"name": lambda a: a.name, "created_at": lambda a: a.created_at, "updated_at": lambda a: a.updated_at}


def _fold(s: str) -> str:
    """Postgres `translate(lower(x), 'ı', 'i')` (UTF-8 `lower`: `İ` → `i`)."""
    return s.replace("İ", "i").lower().replace("ı", "i")


class FakeMarketplaceStore:
    """`MarketplaceStore`: paketler (son sürüm, kitle), kurulumlar ve kurulu ajanlar. Kaldırma olayı `events`'e,
    erişim değişikliği denetimi `audit`'e (kurum, eylem, kayıt, ayrıntı) yazılır."""

    def __init__(self, rows: tuple[CatalogRow, ...] | list[CatalogRow] = ()) -> None:
        self.packages_: dict[str, dict] = {}              # slug → paket (sürümler, kitle)
        self.items: dict[tuple[UUID, str], dict] = {}     # (kurum, kısa ad) → kurulum
        self.events: list[InstallationRemoved] = []
        self.audit: list[tuple[UUID, str, str, dict]] = []
        for r in rows:                                    # kart satırı: herkese açık kitle bilgisiyle
            c = r.card
            self.publish(c.slug, c.version, c.name, c.config_schema, visibility=r.visibility, kind=c.kind,
                         publisher=c.publisher, description=c.description, package_id=r.package_id,
                         audience_all=r.in_audience)

    # operatörün katalog yazımı (testin tohumu)
    def publish(self, slug: str, version: int, name: str, schema: ConfigSchema = ConfigSchema(), *,
                visibility: str = "internal", kind: str = "sealed", publisher: str = "Hisar", description: str = "Açıklama",
                audience: tuple[UUID, ...] = (), hide_tools: bool = False, sealed: str = "mühürlü",
                category: str | None = None, release_note: str | None = None, package_id: UUID | None = None,
                audience_all: bool = False) -> UUID:
        p = self.packages_.setdefault(slug, {"id": package_id or uuid4(), "slug": slug, "versions": {},
                                             "audience": set(), "audience_all": False})
        p.update(visibility=visibility, kind=kind, publisher=publisher, hide_tools=hide_tools)
        p["audience"] = set(audience)
        p["audience_all"] = audience_all
        p["versions"][version] = {"name": name, "description": description, "category": category,
                                  "release_note": release_note, "schema": schema, "sealed": sealed,
                                  "published_at": datetime.now(UTC)}
        return p["id"]

    def _card(self, p: dict, version: int) -> PackageCard:
        v = p["versions"][version]
        return PackageCard(p["slug"], p["publisher"], p["kind"], version, v["name"], v["description"], v["category"],
                           v["release_note"], v["schema"], v["published_at"])

    def _catalog_row(self, tenant_id, p: dict) -> CatalogRow:
        return CatalogRow(p["id"], p["visibility"], p["audience_all"] or tenant_id in p["audience"],
                          self._card(p, max(p["versions"])))

    async def packages(self, tenant_id):
        return sorted((self._catalog_row(tenant_id, p) for p in self.packages_.values()), key=lambda r: r.card.name)

    async def package(self, tenant_id, slug):
        p = self.packages_.get(slug)
        return self._catalog_row(tenant_id, p) if p else None

    async def version_schema(self, package, version):
        p = self.packages_.get(package)
        v = p["versions"].get(version) if p else None
        return v["schema"] if v else None

    # kurulumlar (kurum başına)
    @staticmethod
    def _installation(i: dict) -> Installation:
        return Installation(i["id"], i["slug"], i["package"], i["version"], dict(i["config"]), i["status"],
                            i["installed_by"], i["created_at"], i["updated_at"], tuple(i["allowed_groups"]))

    async def installations(self, tenant_id):
        return [self._installation(i) for (t, s), i in sorted(self.items.items(), key=lambda kv: kv[0][1])
                if t == tenant_id]

    async def installation(self, tenant_id, slug):
        i = self.items.get((tenant_id, slug))
        return self._installation(i) if i else None

    async def count_installations(self, tenant_id):
        return sum(t == tenant_id for t, _ in self.items)

    async def add_installation(self, tenant_id, package_id, version, slug, config, actor):
        if (tenant_id, slug) in self.items:
            raise AppError("installation_exists", 409, "Bu kısa adla kurulu bir ajan var")
        package = next(p["slug"] for p in self.packages_.values() if p["id"] == package_id)
        now = datetime.now(UTC)
        self.items[(tenant_id, slug)] = {"id": uuid4(), "slug": slug, "package": package, "version": version,
                                         "config": _stored(config), "status": "active", "installed_by": actor,
                                         "created_at": now, "updated_at": now, "allowed_groups": ()}
        return await self.installation(tenant_id, slug)

    async def update_installation(self, tenant_id, slug, *, version=None, config=None, status=None):
        i = self.items.get((tenant_id, slug))
        if i is not None:
            i.update(version=version or i["version"], config=_stored(config) if config is not None else i["config"],
                     status=status or i["status"], updated_at=datetime.now(UTC))
        return await self.installation(tenant_id, slug)

    async def remove_installation(self, tenant_id, slug):
        i = self.items.pop((tenant_id, slug), None)
        if i is not None:
            self.events.append(InstallationRemoved(tenant_id, i["id"], slug))
        return i is not None

    async def set_access(self, tenant_id, slug, groups, actor):
        i = self.items.get((tenant_id, slug))
        if i is None:
            raise AppError("not_found", 404, "Bulunamadı")
        before = tuple(i["allowed_groups"])
        i.update(allowed_groups=tuple(groups), updated_at=datetime.now(UTC))
        if before != tuple(groups):
            self.audit.append((tenant_id, "installation.access", str(i["id"]),
                               {"by": actor, "old_groups": list(before), "groups": list(groups)}))
        return await self.installation(tenant_id, slug)

    # harness'in yüzü (kurulu ajan + mühürlü içerik)
    def _agent(self, i: dict) -> InstalledAgent:
        p = self.packages_[i["package"]]
        v = p["versions"][i["version"]]
        return InstalledAgent(i["id"], i["slug"], v["name"], v["description"], p["slug"], i["version"], p["kind"],
                              p["hide_tools"], dict(i["config"]), i["status"], v["schema"], v["sealed"],
                              i["created_at"], i["updated_at"], tuple(i["allowed_groups"]))

    def _catalog(self, tenant_id, name):
        return [self._agent(i) for (t, _), i in self.items.items()
                if t == tenant_id and not i["allowed_groups"] and (name is None or _fold(name) in _fold(
                    self.packages_[i["package"]]["versions"][i["version"]]["name"]))]

    async def agents(self, tenant_id, *, name, sort, descending, limit, offset):
        rows = sorted(self._catalog(tenant_id, name), key=lambda a: a.slug)
        rows = sorted(rows, key=_SORT[sort], reverse=descending)       # ikincil sıra kısa ad (artan)
        return rows[offset:offset + limit]

    async def count_agents(self, tenant_id, name):
        return len(self._catalog(tenant_id, name))

    async def agent(self, tenant_id, slug):
        i = self.items.get((tenant_id, slug))
        return self._agent(i) if i else None

    def add_agent(self, tenant_id: UUID, agent: InstalledAgent) -> None:
        """Kurulu ajanı doğrudan koyar (harness birim testleri): paketi ve kurulumu ajandan kurar."""
        self.publish(agent.package, agent.version, agent.name, agent.config_schema, kind=agent.kind,
                     description=agent.description, hide_tools=agent.hide_tools, sealed=agent.sealed_content)
        self.items[(tenant_id, agent.slug)] = {
            "id": agent.id, "slug": agent.slug, "package": agent.package, "version": agent.version,
            "config": dict(agent.config), "status": agent.status, "installed_by": "", "created_at": agent.created_at,
            "updated_at": agent.updated_at, "allowed_groups": tuple(agent.allowed_groups)}


class FakeMarketplaceLimits:
    """`TenantLimits` (pazaryerinin okuduğu üç kısıt): pazaryeri açık / kapalı, kurulum sınırı, grup sınırı."""

    def __init__(self, enabled: int = 1, cap: int = 20) -> None:
        self.values = {Limit.MARKETPLACE_ENABLED: enabled, Limit.INSTALLATIONS_PER_TENANT: cap,
                       Limit.RESOURCE_GROUPS_MAX: 20}

    async def get(self, tenant_id, limit):
        return self.values[limit]

