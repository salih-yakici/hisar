"""Uç düzeyi erişim haritası (YT, ANAYASA §7.18): her kurum ucu (current_principal) haritada — izinlere bağlı ya da
açıkça MEMBER; haritada var olmayan uç yok; izinler katalogda."""
from fastapi.routing import APIRoute

from apps.portal_api.api.platform.access_map import ACCESS
from apps.portal_api.main import create_app
from hisar_core.permissions import CATALOG, permissions_for_role

# Rolsüz açık uçlar yalnızca kimlik uçları (TL 2026-11-18): kurum üyesinin işleri de izne bağlı ki her rol (misafir,
# salt okur …) kodsuz tanımlanabilsin. Bu listeye ekleme TL kararıdır.
IDENTITY_ROUTES = {"GET /tenants/me", "GET /status", "GET /usage/me", "GET /mcp/oauth/callback",
                   "POST /change-requests/{request_id}/withdraw"}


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


def test_only_identity_routes_are_open_to_any_member():
    assert {k for k, v in ACCESS.items() if not v} == IDENTITY_ROUTES


def test_member_keeps_todays_member_routes():
    """Davranış: üyenin bugün kullandığı her uç sistem üye rolünün izinleriyle açık; kapanan yalnızca TL kararı."""
    member = permissions_for_role("member")
    closed = {k for k, v in ACCESS.items() if not {p.value for p in v} <= member}
    assert {"GET /users", "PATCH /users/{user_id}", "GET /api-keys", "GET /guardrails/profiles"} <= closed
    for key in ("POST /chat/stream", "GET /assistants", "POST /tasks", "POST /voice/speech", "GET /memory",
                "POST /mcp/oauth/start", "GET /collections", "GET /models"):
        assert key not in closed, key


def test_resource_level_routes_are_gated_by_module_view_only():
    """YT3 §4: kaynak kademeli uçlar adıyla listede; kapıda yalnızca modülün görme izni (karar serviste)."""
    from apps.portal_api.api.platform.access_map import RESOURCE_LEVEL
    from hisar_core.permissions import Perm

    assert ACCESS.keys() >= RESOURCE_LEVEL
    views = {Perm.COLLECTIONS_VIEW, Perm.ASSISTANTS_VIEW}
    assert {k: v for k, v in ACCESS.items() if k in RESOURCE_LEVEL and not (len(v) == 1 and v[0] in views)} == {}
