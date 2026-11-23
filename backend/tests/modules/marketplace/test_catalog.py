"""Pazaryeri kataloğu ve kurulumları (MP adım 3): pazaryeri kapalıyken boş / 404, görünürlük (public herkese,
private / internal kitleye), kurulum sınırı ve kısa ad, değerlerin doğrulanması, yükseltmede geçersiz değer hiçbir
şeyi değiştirmez (eski sürüm sürer)."""
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from hisar_core.errors import AppError
from modules.harness.contract import ConfigField, ConfigSchema
from modules.marketplace.contract import PackageCard
from modules.marketplace.ports import CatalogRow
from modules.marketplace.services.catalog import MarketplaceService
from tests.contracts.harness.fakes import FakeContextValidator
from tests.contracts.marketplace.fakes import FakeMarketplaceLimits, FakeMarketplaceStore

T = uuid4()
SCHEMA = ConfigSchema((ConfigField("ton", "select", "Ton", required=True, options=("resmi", "samimi")),))


def _row(slug, visibility="public", in_audience=False, version=1, schema=SCHEMA):
    card = PackageCard(slug, "Hisar", "sealed", version, slug.title(), "Açıklama", None, None, schema,
                       datetime.now(UTC))
    return CatalogRow(uuid4(), visibility, in_audience, card)


def _svc(rows, **limits):
    store = FakeMarketplaceStore(rows)
    return MarketplaceService(store, FakeMarketplaceLimits(**limits), FakeContextValidator()), store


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
    store.publish("ornek", 2, "Ornek", stricter, visibility="public")
    with pytest.raises(AppError) as e:
        await svc.upgrade(T, "ornek")
    assert e.value.code == "config_invalid" and (await svc.installation(T, "ornek")).version == 1   # eski sürüm sürer
    upgraded = await svc.upgrade(T, "ornek", {"ton": "kurumsal"})
    assert (upgraded.version, upgraded.config) == (2, {"ton": "kurumsal"})
    assert (await svc.upgrade(T, "ornek")).version == 2                          # güncel: değişiklik yok
