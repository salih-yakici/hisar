"""Pazaryeri kataloğu ve kurulumları (MP adım 3): pazaryeri kapalıyken boş / 404, görünürlük (public herkese,
private / internal kitleye), kurulum sınırı ve kısa ad, değerlerin doğrulanması, yükseltmede geçersiz değer hiçbir
şeyi değiştirmez (eski sürüm sürer)."""
from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from hisar_core.limits import Limit
from modules.harness.contract import ConfigField, ConfigSchema
from modules.marketplace.contract import Installation, PackageCard
from modules.marketplace.ports import CatalogRow
from modules.marketplace.services.catalog import MarketplaceService

T = uuid4()
SCHEMA = ConfigSchema((ConfigField("ton", "select", "Ton", required=True, options=("resmi", "samimi")),))


def _row(slug, visibility="public", in_audience=False, version=1, schema=SCHEMA):
    card = PackageCard(slug, "Hisar", "sealed", version, slug.title(), "Açıklama", None, None, schema,
                       datetime.now(UTC))
    return CatalogRow(uuid4(), visibility, in_audience, card)


class Store:
    def __init__(self, rows):
        self.rows, self.items, self.schemas = {r.card.slug: r for r in rows}, {}, {}
        self.owners, self.audit = {}, []         # kurulum → kurum (RLS gibi); erişim denetimi
        for r in rows:
            self.schemas[(r.card.slug, r.card.version)] = r.card.config_schema

    async def packages(self, tenant_id):
        return list(self.rows.values())

    async def package(self, tenant_id, slug):
        return self.rows.get(slug)

    async def version_schema(self, package, version):
        return self.schemas.get((package, version))

    async def installations(self, tenant_id):
        return list(self.items.values())

    async def installation(self, tenant_id, slug):
        return self.items.get(slug) if self.owners.get(slug, tenant_id) == tenant_id else None

    async def count_installations(self, tenant_id):
        return len(self.items)

    async def add_installation(self, tenant_id, package_id, version, slug, config, actor):
        if slug in self.items:
            raise AppError("installation_exists", 409, "x")
        package = next(r.card.slug for r in self.rows.values() if r.package_id == package_id)
        self.items[slug] = Installation(uuid4(), slug, package, version, config, "active", actor)
        self.owners[slug] = tenant_id
        return self.items[slug]

    async def set_access(self, tenant_id, slug, groups, actor):
        cur = await self.installation(tenant_id, slug)
        if cur is None:
            raise AppError("not_found", 404, "Bulunamadı")
        if cur.allowed_groups != groups:
            self.audit.append(("installation.access", slug, actor, groups))
        self.items[slug] = replace(cur, allowed_groups=groups)
        return self.items[slug]

    async def update_installation(self, tenant_id, slug, *, version=None, config=None, status=None):
        cur = self.items[slug]
        self.items[slug] = replace(cur, version=version or cur.version,
                                   config=config if config is not None else cur.config, status=status or cur.status)
        return self.items[slug]

    async def remove_installation(self, tenant_id, slug):
        return self.items.pop(slug, None) is not None


class Limits:
    def __init__(self, enabled=1, cap=20):
        self.values = {Limit.MARKETPLACE_ENABLED: enabled, Limit.INSTALLATIONS_PER_TENANT: cap,
                       Limit.RESOURCE_GROUPS_MAX: 20}

    async def get(self, tenant_id, limit):
        return self.values[limit]


class Contexts:
    """Harness'in doğrulayıcısı gibi: select seçenek dışıysa config_invalid."""

    async def validate(self, tenant_id, schema, values):
        for f in schema.fields:
            if f.required and values.get(f.key) not in f.options:
                raise AppError("config_invalid", 422, "Yapılandırma geçersiz", [{"field": f.key, "issue": "invalid"}])
        return dict(values)

    def json_schema(self, schema):
        return {}


def _svc(rows, **limits):
    store = Store(rows)
    return MarketplaceService(store, Limits(**limits), Contexts()), store


async def test_closed_marketplace_is_empty_and_404():
    svc, _ = _svc([_row("ornek")], enabled=0)
    assert await svc.list(T) == []
    for call in (svc.get(T, "ornek"), svc.installations(T), svc.install(T, "ornek", "ornek", {"ton": "resmi"}, "u")):
        with pytest.raises(AppError) as e:
            await call
        assert e.value.code == "not_found"


async def test_visibility_public_or_audience_only():
    svc, _ = _svc([_row("acik"), _row("ozel", "private"), _row("kitle", "private", True),
                   _row("ic", "internal"), _row("ic-test", "internal", True)])
    assert sorted(c.slug for c in await svc.list(T)) == ["acik", "ic-test", "kitle"]
    for hidden in ("ozel", "ic"):
        with pytest.raises(AppError) as e:
            await svc.install(T, hidden, "x-" + hidden, {"ton": "resmi"}, "u")
        assert e.value.code == "not_found"                                       # varlık sızdırılmaz


async def test_install_validates_slug_values_and_limit():
    svc, store = _svc([_row("ornek")], cap=1)
    with pytest.raises(AppError) as e:
        await svc.install(T, "ornek", "Kötü Ad", {"ton": "resmi"}, "u")
    assert e.value.code == "validation_error"
    with pytest.raises(AppError) as e:
        await svc.install(T, "ornek", "ornek", {"ton": "kaba"}, "u")
    assert e.value.code == "config_invalid" and e.value.details == [{"field": "ton", "issue": "invalid"}]
    made = await svc.install(T, "ornek", "ornek", {"ton": "resmi"}, "u-1")
    assert (made.slug, made.version, made.installed_by) == ("ornek", 1, "u-1")
    with pytest.raises(AppError) as e:
        await svc.install(T, "ornek", "ikinci", {"ton": "resmi"}, "u")
    assert e.value.code == "installation_limit_reached"
    assert (await svc.configure(T, "ornek", {"ton": "samimi"})).config == {"ton": "samimi"}
    await svc.remove(T, "ornek")
    with pytest.raises(AppError):
        await svc.installation(T, "ornek")


async def test_upgrade_keeps_old_version_when_values_do_not_fit_new_schema():
    svc, store = _svc([_row("ornek")])
    await svc.install(T, "ornek", "ornek", {"ton": "resmi"}, "u")
    stricter = ConfigSchema((ConfigField("ton", "select", "Ton", required=True, options=("kurumsal",)),))
    store.rows["ornek"] = _row("ornek", version=2, schema=stricter)
    with pytest.raises(AppError) as e:
        await svc.upgrade(T, "ornek")
    assert e.value.code == "config_invalid" and (await svc.installation(T, "ornek")).version == 1   # eski sürüm sürer
    upgraded = await svc.upgrade(T, "ornek", {"ton": "kurumsal"})
    assert (upgraded.version, upgraded.config) == (2, {"ton": "kurumsal"})
    assert (await svc.upgrade(T, "ornek")).version == 2                          # güncel: değişiklik yok
