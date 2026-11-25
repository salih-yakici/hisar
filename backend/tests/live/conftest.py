"""Canlı testler için ortak kurulum: yalnızca yerel yığına karşı (security Y15), `make test-live` ile.

Yalıtım:
- Kurum onayı ve askı üretimdeki yoldan: çalışan ops-api konteynerindeki CLI (`make tenant-approve` ile aynı komut;
  kurum realm'ini açan imza anahtarı kasada, konağa açılmaz). Giriş yapan testler çalışan portal-api'ye Traefik
  üzerinden gider (kurum realm'i istemci kimliği de kasada).
- Süreç içi kod (agent-service, depolar) uygulama veritabanı kullanıcısıyla: kasanın geçici kullanıcısı, RLS'e tabi
  (`make test-live` verir, bitince düşer). hisar_owner (`owner_exec`) yalnızca tohum ve temizlik içindir.
- Her koşu benzersiz kısa ad (`canli-…`) ve e-posta (`@canli.test`); her fikstür kurduğu kurumu, realm'i, LiteLLM
  takımını ve anahtarlarını, başvuru hesabını finally'de siler. Oturum başında yarıda kalmış eski artıklar silinir —
  yalnızca LIVE_PREFIXES / LIVE_EMAIL_DOMAINS (her silmede assert).
"""
import asyncio
import logging
import os
import secrets
import shlex
import uuid
from urllib.parse import urlparse

import httpx
import pytest

from hisar_core.config import INFRA_DIR, get_settings
from hisar_core.permissions import permissions_for_role

from .db_helpers import drop_tenant, owner_exec
from .keycloak_helpers import (
    ENV,
    MAILPIT,
    PROXY,
    admin_client,
    create_user,
    delete_realm,
    realm_names,
    realm_subject,
    set_password,
)

PASSWORD = "Canli-Test-" + secrets.token_hex(6)
LIVE_PREFIXES = ("canli-", "anahtar-")                     # kısa ad; anahtar-: eski provisioned_tenant artığı
LIVE_EMAIL_DOMAINS = ("@canli.test", "@anahtar.test", "@kayit.test", "@davet.test")   # eski koşuların alanları
OPERATOR = "operator:canli-test"                           # ops-api denetim kaydında görünen ad
# Etkin izinler izdüşümüyle (YT1.l): canlı tohum da sahibin varsayılanını yazar
_OWNER_PERMS = sorted(permissions_for_role("owner"))
_OWNER_SQL = ("INSERT INTO users (tenant_id, idp_subject, email, role, permissions) "
              "VALUES (:t, :sub, :e, 'owner', :p)")

log = logging.getLogger("hisar.live")


@pytest.hookimpl(trylast=True)             # `-m 'not live'` seçiminden sonra: varsayılan koşuyu etkilemez
def pytest_collection_modifyitems(config, items):
    """Canlı yardımcılar master realm yöneticisi ve hisar_owner kullanır, kurum ve denetim kaydı siler: yalnızca
    HISAR_ENV=local yığına ve yerel adreslere karşı (security Y15); uygulama kullanıcısı kasadan gelmeli."""
    if not any(item.get_closest_marker("live") for item in items):
        return
    from apps.ops_api.config import get_ops_settings

    if ENV.get("HISAR_ENV") != "local":
        pytest.exit("Canlı testler yalnızca HISAR_ENV=local yığına karşı koşar (infra/.env)", returncode=2)
    s = get_ops_settings()
    urls = [s.keycloak_public_url, s.litellm_base_url, s.database_url or "", s.migration_database_url or "",
            s.ops_database_url or "", PROXY, MAILPIT]
    hosts = {urlparse(u.replace("+psycopg", "")).hostname for u in urls if u}
    if not hosts <= {"localhost", "127.0.0.1"}:
        pytest.exit(f"Canlı testler yalnızca yerel yığına karşı koşar; bulunan: {sorted(hosts)}", returncode=2)
    if urlparse(s.database_url.replace("+psycopg", "")).username in (None, "ci"):
        pytest.exit("Uygulama veritabanı kullanıcısı yok: make test-live (kasanın live-tests kimliği)", returncode=2)


async def ops_cli(*args: str) -> str:
    """Operatör komutu çalışan ops-api konteynerinde (Makefile OPS_CLI ile aynı; kasa orada). Çıktıyı döner."""
    compose = shlex.split(os.environ.get("COMPOSE", "docker compose --env-file .env -f compose.yml"))
    proc = await asyncio.create_subprocess_exec(
        *compose, "exec", "-T", "-e", f"HISAR_OPERATOR={OPERATOR}", "ops-api", "python", "-m", "apps.ops_api.cli",
        *args, cwd=INFRA_DIR, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    out, err = await asyncio.wait_for(proc.communicate(), timeout=180)
    assert proc.returncode == 0, f"ops-api {args[0]}: {err.decode(errors='replace')[-500:]}"
    return out.decode()


def _llm() -> httpx.AsyncClient:
    from apps.ops_api.config import get_ops_settings

    s = get_ops_settings()
    return httpx.AsyncClient(base_url=s.litellm_base_url, headers={"Authorization": f"Bearer {s.litellm_master_key}"},
                             timeout=30)


async def _drop_teams(slug: str, tenant_id) -> None:
    """Kurumun LiteLLM takımı (kiracı kimliği ya da kısa adla) ve anahtarları."""
    async with _llm() as llm:
        teams = [t["team_id"] for t in (await llm.get("/team/list")).json()
                 if (t.get("metadata") or {}).get("tenant_id") == str(tenant_id) or t.get("team_alias") == slug]
        for team in teams:
            keys = (await llm.get("/key/list", params={"team_id": team, "return_full_object": "true"})).json()["keys"]
            if keys:
                await llm.post("/key/delete", json={"keys": [k["token"] for k in keys]})
        if teams:
            await llm.post("/team/delete", json={"team_ids": teams})


async def drop_applicant(email: str) -> None:
    """Başvuru realm'indeki hesap (onaydan sonra da kalabilir)."""
    assert email.endswith(LIVE_EMAIL_DOMAINS), email
    admin = await admin_client()
    try:
        for u in (await admin.get("/users", params={"email": email, "exact": "true"})).json():
            await admin.delete(f"/users/{u['id']}")
    finally:
        await admin.aclose()


async def purge(entries: list[dict]) -> None:
    """Canlı kurumların her izi: LiteLLM, kurum realm'i, başvuru hesabı, kiracı satırı. Her adım denenir; ilk hata
    sonda yükselir (teardown yarım kalmasın)."""
    errors: list[BaseException] = []

    async def step(coro) -> None:
        try:
            await coro
        except Exception as exc:      # kalan adımlar yine koşar, hata sonda (iz logda)
            log.warning("live.purge_step_failed", exc_info=True)
            errors.append(exc)
    for e in entries:
        assert e["slug"].startswith(LIVE_PREFIXES), e["slug"]
        await step(_drop_teams(e["slug"], e.get("tenant_id")))
        if e.get("realm", True):
            await step(delete_realm(e["slug"]))
        if e.get("email"):
            await step(drop_applicant(e["email"]))
        if e.get("tenant_id"):
            await step(drop_tenant(uuid.UUID(str(e["tenant_id"]))))
    if errors:
        raise errors[0]


@pytest.fixture(scope="session", autouse=True)
async def _sweep_leftovers():
    """Önceki koşudan yarıda kalan artıklar (yalnızca canlı test önekleri): kiracı, realm, LiteLLM takımı, başvuru
    hesabı. Yığının bir kısmı kapalıysa (yalnızca Redis testleri) sessizce geçer."""
    from sqlalchemy.exc import OperationalError

    from apps.ops_api.config import get_ops_settings
    from hisar_core.db import make_engine
    from hisar_core.org_token import realm_of_slug
    from modules.platform.adapters.pg_ops import PgOpsDirectory

    try:
        engine = make_engine(get_ops_settings().ops_database_url)
        try:
            rows = await PgOpsDirectory(engine).list()
        finally:
            await engine.dispose()
        entries = {r["slug"]: {"slug": r["slug"], "tenant_id": r["tenant_id"]}
                   for r in rows if r["slug"].startswith(LIVE_PREFIXES)}
        realm_prefixes = tuple(realm_of_slug(p) for p in LIVE_PREFIXES)
        for name in await realm_names():
            if name.startswith(realm_prefixes):
                slug = name.removeprefix(realm_of_slug(""))
                entries.setdefault(slug, {"slug": slug})
        await purge(list(entries.values()))
        admin = await admin_client()
        try:
            for domain in LIVE_EMAIL_DOMAINS:
                for u in (await admin.get("/users", params={"email": domain, "max": "500"})).json():
                    if (u.get("email") or "").endswith(domain):
                        await admin.delete(f"/users/{u['id']}")
        finally:
            await admin.aclose()
    except (httpx.ConnectError, OSError, OperationalError):
        pass
    yield


@pytest.fixture
async def portal_limits():
    """Testler Traefik üzerinden tek istemci adresiyle gelir: giriş / kayıt sayaçları testler arasında birikmesin
    (yerel Redis, bakım kullanıcısı). Sınırın kendisi değişmez."""
    from redis.asyncio import Redis

    r = Redis(host="localhost", username="admin", password=ENV["REDIS_ADMIN_PASSWORD"])
    try:
        for pattern in ("rl:login:*", "rl:callback:*", "rl:signup:*"):
            async for key in r.scan_iter(match=pattern):
                await r.delete(key)
    finally:
        await r.aclose()


async def _require_keycloak() -> None:
    try:
        await (await admin_client()).aclose()
    except httpx.ConnectError:
        pytest.skip("Keycloak çalışmıyor (make up)")


async def _approve(prefix: str, made: list[dict]) -> dict:
    """Üretimdeki yol: başvuru (başvuru realm'inde hesap + onay bekleyen kiracı + sahip satırı) → ops-api CLI onayı
    (kurum realm'i, sahip rol:owner, kimlik taşıma, LiteLLM takımı) → parola (kurulum e-postası yerine). Kayıt önce
    `made`'e girer: yarıda kalırsa da temizlenir."""
    run = secrets.token_hex(3)
    entry = {"slug": f"{prefix}-{run}", "email": f"{prefix}-{run}@canli.test", "tenant_id": uuid.uuid4()}
    made.append(entry)
    slug, email, tid = entry["slug"], entry["email"], entry["tenant_id"]
    admin = await admin_client()
    try:
        applicant = await create_user(admin, email, PASSWORD)
    finally:
        await admin.aclose()
    await owner_exec(tid, "INSERT INTO tenants (id, name, slug, requested_by) VALUES (:t, :n, :s, :sub)",
                     {"n": f"Canlı {slug}", "s": slug, "sub": applicant})
    await owner_exec(tid, _OWNER_SQL, {"sub": applicant, "e": email, "p": _OWNER_PERMS})
    out = await ops_cli("approve", slug)
    assert f"{slug}: active" in out, out
    entry["uid"] = await realm_subject(slug, email)
    await set_password(slug, entry["uid"], email, PASSWORD)
    return entry


@pytest.fixture
async def two_tenants(portal_limits):
    """İki etkin kurum, her birinin sahibi kurum realm'inde (rol:owner, parolalı)."""
    await _require_keycloak()
    made: list[dict] = []
    try:
        for name in ("a", "b"):
            await _approve(f"canli-{name}", made)
        yield made
    finally:
        await purge(made)


@pytest.fixture
async def provisioned_tenant(portal_limits):
    """Etkin kurum (realm + LiteLLM takımı + parolalı sahip) ve LiteLLM yönetim istemcisi (`llm`)."""
    await _require_keycloak()
    made: list[dict] = []
    llm = _llm()
    try:
        entry = await _approve("canli-k", made)
        yield {**entry, "llm": llm}
    finally:
        await llm.aclose()
        await purge(made)


def _master_key() -> str:
    from dotenv import dotenv_values  # pydantic-settings bağımlılığı

    from hisar_core.config import ENV_FILE

    return os.environ.get("LITELLM_MASTER_KEY") or dotenv_values(ENV_FILE).get("LITELLM_MASTER_KEY", "")


@pytest.fixture
async def tenant_key():
    """Canlı LiteLLM takımı ve ona bağlı müşteri anahtarı + kiracı satırı: (anahtar, kiracı kimliği, yönetici istemcisi)."""
    base, master = get_settings().litellm_base_url, _master_key()
    tenant_id = str(uuid.uuid4())
    slug = f"canli-h-{tenant_id[:8]}"                  # canlı test öneki: yarıda kalırsa oturum başında silinir
    async with httpx.AsyncClient(base_url=base, headers={"Authorization": f"Bearer {master}"}) as admin:
        try:
            r = await admin.post("/team/new", json={"team_alias": slug,
                                                    "metadata": {"tenant_id": tenant_id}})
        except httpx.ConnectError:
            pytest.skip("LiteLLM yerelde çalışmıyor (make up)")
        r.raise_for_status()
        team_id = r.json()["team_id"]
        try:
            yield await _seed(admin, team_id, tenant_id, slug)
        finally:
            await purge([{"slug": slug, "tenant_id": tenant_id, "realm": False}])


async def _seed(admin: httpx.AsyncClient, team_id: str, tenant_id: str, slug: str):
    # Z9: anahtar kiracının takımına bağlı olmalı; agent-service takımı kiracıyla eşler
    r = await admin.post("/key/generate", json={
        "team_id": team_id, "key_alias": f"test-0.3-{tenant_id[:8]}", "max_budget": 1,
        "metadata": {"tenant_id": tenant_id},
    })
    r.raise_for_status()
    key = r.json()["key"]
    await owner_exec(uuid.UUID(tenant_id), "INSERT INTO tenants (id, name, slug, status, litellm_team_id) "
                     "VALUES (:t, 'Harcama', :s, 'active', :team)",
                     {"s": slug, "team": team_id})
    return key, tenant_id, admin
