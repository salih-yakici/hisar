"""Operatör aracı: kiracı başvurularını listele / onayla / reddet / tamamla (ADR-014).

  uv run python -m portal_api.cli pending
  uv run python -m portal_api.cli list [--status active]
  uv run python -m portal_api.cli approve <slug>
  uv run python -m portal_api.cli reject  <slug> --reason "<gerekçe>"
  uv run python -m portal_api.cli resume  <slug>
  uv run python -m portal_api.cli mcp-pending
  uv run python -m portal_api.cli mcp-approve <bağlantı-id>
  uv run python -m portal_api.cli mcp-reject  <bağlantı-id> --reason "<gerekçe>"

Bağlama main.py gibi burada: somut adaptörleri bilen bir giriş noktası (ANAYASA §4).
"""
import argparse
import asyncio
import getpass
import socket
import sys
import uuid

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from hisar_core.db import make_engine
from hisar_core.errors import AppError
from modules.inference.adapters.toml_catalog import catalog
from portal_api.adapters.litellm_admin import LiteLLMAdmin
from portal_api.config import get_ops_settings
from portal_api.domain.tenant import TenantStatus
from portal_api.ops_dependencies import build_mcp, build_pricing, build_provisioning
from portal_api.repositories.ops import PgOpsDirectory, PgOpsMcpQueue


def operator_identity() -> str:
    """Denetim kaydı için operatör: işletim sistemi kullanıcısı @ makine.

    Bilinen sınır (security Z12): bu kimlik makineye erişimi olan biri tarafından
    taklit edilebilir; güçlü kimlik 1.9'da yönetim makinesi + SSH/bastion kaydıyla.
    """
    return f"operator:{getpass.getuser()}@{socket.gethostname()}"


async def _mcp(args: argparse.Namespace, app_engine: AsyncEngine, ro_engine: AsyncEngine) -> int:
    """MCP bağlantı onayı (ADR-021): adresi ve kartı gözden geçir — bulut kartında veri dışarı çıkar."""
    queue = PgOpsMcpQueue(ro_engine)
    if args.command == "mcp-pending":
        rows = await queue.pending()
        for r in rows:
            print(f"{r['connection_id']}  {r['tenant_slug']:<24} {r['created_at']:%Y-%m-%d %H:%M}  "
                  f"{r['hosting']:<9} {(r['catalog_slug'] or 'özel'):<14} {r['name'][:28]:<28} {r['url']}")
        print(f"\n{len(rows)} bekleyen bağlantı")
        return 0
    tenant_id = await queue.tenant_of(args.connection_id)
    if tenant_id is None:
        print("HATA: bağlantı bulunamadı", file=sys.stderr)
        return 1
    async with httpx.AsyncClient(timeout=60.0) as http:
        reviewed = await build_mcp(http, app_engine).review(
            tenant_id, args.connection_id, args.command == "mcp-approve", operator_identity(),
            getattr(args, "reason", None))
    print(f"{reviewed.id}: {reviewed.status}")
    return 0


async def _run(args: argparse.Namespace) -> int:
    s = get_ops_settings()
    if not (s.ops_database_url and s.litellm_master_key and s.kc_admin_client_secret):
        print("HATA: OPS_DATABASE_URL, LITELLM_MASTER_KEY, KC_ADMIN_CLIENT_SECRET gerekli (infra/.env)",
              file=sys.stderr)
        return 2
    app_engine, ro_engine = make_engine(), make_engine(s.ops_database_url)
    try:
        if args.command.startswith("mcp-"):
            return await _mcp(args, app_engine, ro_engine)
        if args.command in ("pending", "list"):
            status = TenantStatus.PENDING_APPROVAL if args.command == "pending" else args.status
            rows = await PgOpsDirectory(ro_engine).list(TenantStatus(status) if status else None)
            # Taklidi yakalamak için: kısa ad + kurum adı + başvuranın e-posta alan adı (Z10)
            for r in rows:
                print(f"{r['slug']:<28} {r['status']:<17} {r['created_at']:%Y-%m-%d %H:%M}  "
                      f"{(r['name'] or '')[:30]:<30} @{r['requester_email_domain'] or '?':<22} {r['tenant_id']}")
            print(f"\n{len(rows)} kayıt")
            return 0

        async with httpx.AsyncClient(timeout=20.0) as http:
            admin = LiteLLMAdmin(http, base_url=s.litellm_base_url, master_key=s.litellm_master_key,
                                 models=catalog(s.models_file, s.model_backend))
            if args.command == "models-sync":
                created, updated, deleted = await build_pricing(http, ro_engine).sync()
                print(f"LiteLLM modelleri (güncel fiyatla): {created} eklendi, {updated} güncellendi, "
                      f"{deleted} silindi")
                teams, ingest = await admin.sync_models()
                names = catalog(s.models_file, s.model_backend).customer_names()
                print(f"{teams} kurum takımı → {', '.join(names)}")
                print("sistem indeksleme anahtarı güncellendi" if ingest
                      else "sistem indeksleme anahtarı yok (make ingest-key)")
                return 0
            if args.command == "ingest-key":
                key = await admin.create_system_ingest_key()
                # Yalnızca bir kez görünür; hiçbir yerde saklanmaz (ADR-009 istisnası, docs/05)
                print("SYSTEM_INGEST_KEY (yalnızca bir kez gösterilir; infra/.env'e yaz, "
                      "yalnızca ingest-worker'a ver):")
                print(key)
                return 0
            svc = build_provisioning(http, app_engine)
            actor = operator_identity()
            if args.command == "limits-sync":
                # Kurumların team_tpm / team_rpm kısıtları → LiteLLM takımları (Y12); tek kurum ya da hepsi
                ids = [uuid.UUID(args.tenant)] if args.tenant else [
                    r["tenant_id"] for r in await PgOpsDirectory(ro_engine).list()
                    if r["status"] in (TenantStatus.ACTIVE.value, TenantStatus.SUSPENDED.value)]
                done = [i for i in ids if await svc.sync_team_limits(i)]
                print(f"{len(done)} kurum takımının hız sınırı eşitlendi (team_tpm, team_rpm)")
                return 0
            if args.command == "approve":
                t = await svc.approve(args.slug, actor)
                print(f"{t.slug}: {t.status} (Keycloak organizasyonu + LiteLLM takımı hazır, başvurana e-posta)")
            elif args.command == "resume":
                t = await svc.resume(args.slug, actor)
                print(f"{t.slug}: {t.status}")
            elif args.command == "suspend":
                n = await svc.suspend(args.slug, actor, args.reason)
                print(f"{args.slug}: suspended ({n} anahtar anında engellendi)")
            elif args.command == "reactivate":
                n = await svc.reactivate(args.slug, actor)
                print(f"{args.slug}: active ({n} anahtarın engeli kalktı)")
            elif args.command == "reject":
                await svc.reject(args.slug, actor, args.reason)
                print(f"{args.slug}: rejected")
        return 0
    except AppError as exc:
        print(f"HATA [{exc.code}]: {exc.message}", file=sys.stderr)
        return 1
    finally:
        await app_engine.dispose()
        await ro_engine.dispose()


def main() -> int:
    p = argparse.ArgumentParser(prog="tenants", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("pending")
    lst = sub.add_parser("list")
    lst.add_argument("--status", choices=[s.value for s in TenantStatus])
    for name in ("approve", "resume"):
        sub.add_parser(name).add_argument("slug")
    sus = sub.add_parser("suspend")
    sus.add_argument("slug")
    sus.add_argument("--reason", required=True)
    sub.add_parser("reactivate").add_argument("slug")
    sub.add_parser("ingest-key", help="sistem indeksleme anahtarı: yalnızca embedding (docs/05)")
    sub.add_parser("models-sync", help="models.toml değişince takım model izinleri + indeksleme anahtarı (ADR-026)")
    sync = sub.add_parser("limits-sync", help="team_tpm / team_rpm kısıtlarını LiteLLM takımlarına yaz (Y12)")
    sync.add_argument("--tenant", help="yalnızca bu kurum (tenant_id); yoksa etkin ve askıdaki tüm kurumlar")
    sub.add_parser("mcp-pending", help="onay bekleyen MCP bağlantıları (ADR-021)")
    sub.add_parser("mcp-approve").add_argument("connection_id", type=uuid.UUID)
    mrej = sub.add_parser("mcp-reject")
    mrej.add_argument("connection_id", type=uuid.UUID)
    mrej.add_argument("--reason", required=True)
    rej = sub.add_parser("reject")
    rej.add_argument("slug")
    rej.add_argument("--reason", required=True)
    return asyncio.run(_run(p.parse_args()))


if __name__ == "__main__":
    sys.exit(main())
