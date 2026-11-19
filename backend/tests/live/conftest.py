"""Canlı testler için ortak kurulum."""
import secrets
import uuid

import httpx
import pytest

from hisar_core.permissions import permissions_for_role

from .db_helpers import drop_tenant, owner_exec
from .keycloak_helpers import admin_client, create_org, create_user

PASSWORD = "Canli-Test-" + secrets.token_hex(6)
# Etkin izinler izdüşümüyle (YT1.l): canlı tohum da sahibin varsayılanını yazar
_OWNER_PERMS = sorted(permissions_for_role("owner"))
_OWNER_SQL = ("INSERT INTO users (tenant_id, idp_subject, email, role, permissions) "
              "VALUES (:t, :sub, :e, 'owner', :p)")


def pytest_collection_modifyitems(config, items):
    """Canlı yardımcılar master realm yöneticisi ve hisar_owner kullanır, denetim kaydı siler:
    yalnızca yerel yığına karşı çalışır (security Y15)."""
    from urllib.parse import urlparse

    from apps.portal_api.config import get_ops_settings

    s = get_ops_settings()
    urls = [s.keycloak_public_url, s.litellm_base_url, s.database_url or "", s.migration_database_url or ""]
    hosts = {urlparse(u.replace("+psycopg", "")).hostname for u in urls if u}
    if not hosts <= {"localhost", "127.0.0.1"}:
        pytest.exit(f"Canlı testler yalnızca yerel yığına karşı koşar; bulunan: {sorted(hosts)}", returncode=2)


@pytest.fixture
async def two_tenants():
    """Operatörün 1.1.3'te yapacağını elle kurar: aktif kiracı + Keycloak org + üye kullanıcı."""
    try:
        admin = await admin_client()
    except httpx.ConnectError:
        pytest.skip("Keycloak çalışmıyor (make up)")
    run = secrets.token_hex(3)
    made = []
    for name in ("a", "b"):
        slug, email, tid = f"canli-{name}-{run}", f"{name}-{run}@canli.test", uuid.uuid4()
        await owner_exec(tid, "INSERT INTO tenants (id, name, slug, status) VALUES (:t, :n, :s, 'active')",
                          {"n": slug, "s": slug})
        org = await create_org(admin, slug)
        uid = await create_user(admin, email, PASSWORD, org)
        await owner_exec(tid, _OWNER_SQL, {"sub": uid, "e": email, "p": _OWNER_PERMS})
        made.append({"tenant_id": tid, "slug": slug, "email": email, "org": org, "uid": uid})
    yield made
    for m in made:
        await admin.delete(f"/users/{m['uid']}")
        await admin.delete(f"/organizations/{m['org']}")
        await drop_tenant(m["tenant_id"])
    await admin.aclose()




@pytest.fixture
async def provisioned_tenant():
    """Gerçek onay süreciyle kurulmuş kiracı: Keycloak org + LiteLLM takımı + owner (parolalı)."""
    from apps.ops_api.cli import build_provisioning
    from apps.portal_api.config import get_ops_settings
    from hisar_core.db import make_engine

    try:
        admin = await admin_client()
    except httpx.ConnectError:
        pytest.skip("Keycloak çalışmıyor (make up)")
    run = secrets.token_hex(3)
    slug, email, tid = f"anahtar-{run}", f"owner-{run}@anahtar.test", uuid.uuid4()
    uid = await create_user(admin, email, PASSWORD, org_id=None)
    await owner_exec(tid, "INSERT INTO tenants (id, name, slug, requested_by) VALUES (:t, :n, :s, :sub)",
                     {"n": f"Anahtar {run}", "s": slug, "sub": uid})
    await owner_exec(tid, _OWNER_SQL, {"sub": uid, "e": email, "p": _OWNER_PERMS})
    engine = make_engine()
    http = httpx.AsyncClient(timeout=20)
    provisioning = build_provisioning(http, engine)
    await provisioning.approve(slug, "canli-test")
    s = get_ops_settings()
    llm = httpx.AsyncClient(base_url=s.litellm_base_url, headers={"Authorization": f"Bearer {s.litellm_master_key}"})
    try:
        yield {"tenant_id": tid, "slug": slug, "email": email, "provisioning": provisioning, "llm": llm}
    finally:
        teams = [t["team_id"] for t in (await llm.get("/team/list")).json()
                 if (t.get("metadata") or {}).get("tenant_id") == str(tid)]
        for team in teams:
            keys = (await llm.get("/key/list", params={"team_id": team, "return_full_object": "true"})).json()["keys"]
            if keys:
                await llm.post("/key/delete", json={"keys": [k["token"] for k in keys]})
        if teams:
            await llm.post("/team/delete", json={"team_ids": teams})
        for o in (await admin.get("/organizations", params={"search": slug})).json():
            if o.get("alias") == slug:
                await admin.delete(f"/organizations/{o['id']}")
        await admin.delete(f"/users/{uid}")
        await drop_tenant(tid)
        await llm.aclose()
        await http.aclose()
        await engine.dispose()
        await admin.aclose()
