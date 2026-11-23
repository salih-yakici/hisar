"""Kurum realm'i komutları (YT1, ADR-092): şablon eşitleme ve parola belirleme e-postasının yeniden gönderilmesi."""
import argparse
import sys
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from apps.ops_api.dependencies import (
    build_default_roles,
    build_group_projection,
    build_ops_directory,
    build_realms,
    build_role_projection,
    build_setup_emails,
    build_sso_group_migration,
)
from modules.platform.contract import TenantStatus

REALM_COMMANDS = ("realms-sync", "realms-setup-email")


async def _tenants(ro_engine: AsyncEngine, tenant: str | None) -> list[dict[str, Any]]:
    return [r for r in await build_ops_directory(ro_engine).list()
            if r["status"] in (TenantStatus.ACTIVE.value, TenantStatus.SUSPENDED.value)
            and (not tenant or str(r["tenant_id"]) == tenant or r["slug"] == tenant)]


async def run_realm_command(args: argparse.Namespace, http: httpx.AsyncClient, app_engine: AsyncEngine,
                            ro_engine: AsyncEngine) -> int:
    if args.command == "realms-sync":
        # Şablon + izin kataloğu; yoksa açılır. Değişiklik raporu, değer yok. Gruplar Keycloak'a taşınır ve
        # users.groups izdüşümü Keycloak'taki üyeliğe göre (YT2 §5.4); SSO grup eşlemesi IdP eşleyicisine (§5.7);
        # sonra users.role / izinler Keycloak'a göre (gruba verilen roller de izne girer) — fark düzeltilir, raporlanır
        realms, projection = build_realms(http), build_role_projection(http, app_engine)
        groups, sso_groups = build_group_projection(http, app_engine), build_sso_group_migration(http, app_engine)
        default_roles = build_default_roles(http, app_engine)
        rows = await _tenants(ro_engine, args.tenant)
        for r in rows:
            changes = await realms.ensure(r["slug"], r["tenant_id"], r["name"] or r["slug"])
            changes += await default_roles.seed(r["tenant_id"], r["slug"])                   # RS: bir kez
            changes += await groups.reconcile(r["tenant_id"], r["slug"])
            changes += await sso_groups.reconcile(r["tenant_id"], r["slug"])
            changes += await projection.reconcile(r["tenant_id"], r["slug"])
            print(f"{r['slug']:<28} {len(changes):>3} değişiklik  {'; '.join(changes[:4])}")
        print(f"{len(rows)} kurum realm'i eşitlendi")
        return 0
    rows = await _tenants(ro_engine, args.tenant)
    if len(rows) != 1:
        print(f"kurum bulunamadı: {args.tenant}", file=sys.stderr)
        return 2
    await build_setup_emails(http, app_engine).resend(rows[0]["tenant_id"], args.user)
    print(f"parola belirleme e-postası gönderildi: {args.user}", file=sys.stderr)
    return 0
