"""Kurum realm'i komutları (YT1, ADR-092): şablon eşitleme, üyelerin taşınması (§6) ve geri alma.

`realms-migrate` yedeği (JSON satırları) hesap silinmeden ÖNCE stdout'a yazar; rapor stderr'e (make yedeği dosyaya
alır). `realms-restore` yedeği stdin'den okur.
"""
import json
import sys

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from apps.ops_api.dependencies import build_realm_migration, build_realms, build_role_projection
from modules.platform.adapters.pg_ops import PgOpsDirectory
from modules.platform.contract import TenantStatus

REALM_COMMANDS = ("realms-sync", "realms-migrate", "realms-restore")


async def _tenants(ro_engine: AsyncEngine, tenant: str | None) -> list[dict]:
    return [r for r in await PgOpsDirectory(ro_engine).list()
            if r["status"] in (TenantStatus.ACTIVE.value, TenantStatus.SUSPENDED.value)
            and (not tenant or str(r["tenant_id"]) == tenant or r["slug"] == tenant)]


async def run_realm_command(args, http: httpx.AsyncClient, app_engine: AsyncEngine, ro_engine: AsyncEngine) -> int:
    if args.command == "realms-sync":
        # Şablon + izin kataloğu; yoksa açılır. Değişiklik raporu, değer yok.
        # ve users.role izdüşümü Keycloak'taki sistem rolüne göre (fark düzeltilir, raporlanır)
        realms, projection = build_realms(http), build_role_projection(http, app_engine)
        rows = await _tenants(ro_engine, args.tenant)
        for r in rows:
            changes = await realms.ensure(r["slug"], r["tenant_id"], r["name"] or r["slug"])
            changes += await projection.reconcile(r["tenant_id"], r["slug"])
            print(f"{r['slug']:<28} {len(changes):>3} değişiklik  {'; '.join(changes[:4])}")
        print(f"{len(rows)} kurum realm'i eşitlendi")
        return 0
    migration = build_realm_migration(http, app_engine)
    if args.command == "realms-migrate":
        def backup(entry: dict) -> None:
            sys.stdout.write(json.dumps(entry, ensure_ascii=False) + "\n")
            sys.stdout.flush()

        rows = await _tenants(ro_engine, args.tenant)
        for r in rows:
            rep = await migration.migrate(r["tenant_id"], backup)
            missing = f"  BULUNAMADI {len(rep.missing)}" if rep.missing else ""
            missing += "  SSO YENİDEN ONAY GEREKİR" if rep.sso_reapproval else ""
            print(f"{rep.slug:<28} taşındı {rep.moved:>3}  zaten {rep.already:>3}  "
                  f"e-posta {rep.setup_emails:>3}{missing}", file=sys.stderr)
        print(f"{len(rows)} kurum işlendi", file=sys.stderr)
        return 0
    lines = [json.loads(line) for line in sys.stdin if line.strip()]
    for entry in lines:
        await migration.restore(entry)
    print(f"{len(lines)} hesap başvuru realm'ine geri alındı", file=sys.stderr)
    return 0
