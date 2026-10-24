import pytest

from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from modules.knowledge.services.collections_service import CollectionsService
from tests.portal_api.fakes import FakeObjectStore, FakeWorld


@pytest.fixture
def world():
    return FakeWorld()


@pytest.fixture
def store():
    return FakeObjectStore()


@pytest.fixture
def svc(world, store):
    return CollectionsService(world, store)


@pytest.fixture
def acme(world):
    return world.add_tenant("acme")


def _as(tenant, role, groups=()):
    return Principal(tenant.id, Actor.USER, f"kc-{role}", role, tuple(groups))


async def test_admin_creates_and_member_sees_only_allowed(svc, acme):
    admin = _as(acme, Role.ADMIN)
    await svc.create(admin, "Genel", None, [])
    await svc.create(admin, "Hukuk", "Sözleşmeler", ["hukuk"])
    names = lambda cs: sorted(c.name for c in cs)  # noqa: E731
    assert names(await svc.list(_as(acme, Role.MEMBER))) == ["Genel"]
    assert names(await svc.list(_as(acme, Role.MEMBER, ["hukuk"]))) == ["Genel", "Hukuk"]
    assert names(await svc.list(admin)) == ["Genel", "Hukuk"]


async def test_member_cannot_write_and_hidden_collection_is_404(svc, acme):
    hukuk = await svc.create(_as(acme, Role.ADMIN), "Hukuk", None, ["hukuk"])
    with pytest.raises(AppError) as e:
        await svc.create(_as(acme, Role.MEMBER), "X", None, [])
    assert e.value.code == "forbidden"
    with pytest.raises(AppError) as e:
        await svc.get(_as(acme, Role.MEMBER), hukuk.id)
    assert e.value.code == "not_found"           # varlığı sızmaz


async def test_limit_and_unique_name(svc, world, acme):
    world.collections_per_tenant = 1
    admin = _as(acme, Role.ADMIN)
    await svc.create(admin, "Tek", None, [])
    with pytest.raises(AppError) as e:
        await svc.create(admin, "İki", None, [])
    assert e.value.code == "collection_limit_reached"
    world.collections_per_tenant = 5
    with pytest.raises(AppError) as e:
        await svc.create(admin, " Tek ", None, [])
    assert e.value.code == "collection_name_taken"


async def test_group_change_propagates_to_chunks_and_audits_old_value(svc, world, acme):
    admin = _as(acme, Role.ADMIN)
    c = await svc.create(admin, "İK", None, [])
    updated = await svc.update(admin, c.id, None, None, ["ik"], description_set=False)
    assert updated.allowed_groups == ("ik",) and world.chunk_acl[c.id] == ("ik",)
    action, detail = world.audit[-1][1], world.audit[-1][3]
    assert action == "collection.updated" and detail["old_groups"] == [] and detail["groups"] == ["ik"]


async def test_delete_removes_objects_even_if_storage_fails_later(svc, world, store, acme):
    admin = _as(acme, Role.ADMIN)
    c = await svc.create(admin, "Silinecek", None, [])
    store.objects[f"t/{acme.id}/c/{c.id}/d/x/v1"] = b"pdf"
    await svc.delete(admin, c.id)
    assert c.id not in world.collections and not store.objects
    c2 = await svc.create(admin, "Depo kapalı", None, [])
    store.fail = True
    await svc.delete(admin, c2.id)              # DB silindi, nesne süpürücüye kalır; hata dönmez
    assert c2.id not in world.collections


async def test_other_tenants_collection_is_invisible(svc, world, acme):
    other = world.add_tenant("baska")
    theirs = await svc.create(_as(other, Role.ADMIN), "Gizli", None, [])
    with pytest.raises(AppError) as e:
        await svc.delete(_as(acme, Role.OWNER), theirs.id)
    assert e.value.code == "not_found"
    assert theirs.id in world.collections
