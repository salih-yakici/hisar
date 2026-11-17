"""Uç düzeyi erişim haritası (YT, ANAYASA §7.18): her kurum ucu (current_principal) haritada — izinlere bağlı ya da
açıkça MEMBER; haritada var olmayan uç yok; izinler katalogda."""
from fastapi.routing import APIRoute

from apps.portal_api.api.platform.access_map import ACCESS
from apps.portal_api.main import create_app
from hisar_core.permissions import CATALOG


def _flat(routes):
    for r in routes:
        if isinstance(r, APIRoute):
            yield r
        elif hasattr(r, "original_router"):
            yield from _flat(r.original_router.routes)


def _dependency_names(dependant) -> set[str]:
    names = set()
    for s in dependant.dependencies:
        names.add(getattr(s.call, "__name__", ""))
        names |= _dependency_names(s)
    return names


def _tenant_routes() -> set[str]:
    keys = set()
    for r in _flat(create_app().routes):
        if "current_principal" in _dependency_names(r.dependant):
            keys |= {f"{m} {r.path}" for m in r.methods}
    return keys


def test_every_tenant_route_is_declared_and_no_stale_entries():
    routes = _tenant_routes()
    assert len(routes) > 200
    assert sorted(routes - ACCESS.keys()) == [], "yeni kurum ucu erişim haritasına eklenmeli (apps/portal_api/api/platform/access_map.py)"
    assert sorted(ACCESS.keys() - routes) == [], "haritada artık var olmayan uç"


def test_declared_permissions_exist_in_catalog():
    assert all(p in CATALOG for perms in ACCESS.values() for p in perms)
