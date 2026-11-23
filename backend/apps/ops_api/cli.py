"""Operatör aracı: kiracı başvurularını listele / onayla / reddet / tamamla (ADR-014).

  uv run python -m apps.ops_api.cli pending
  uv run python -m apps.ops_api.cli list [--status active]
  uv run python -m apps.ops_api.cli approve <slug>
  uv run python -m apps.ops_api.cli reject  <slug> --reason "<gerekçe>"
  uv run python -m apps.ops_api.cli resume  <slug>
  uv run python -m apps.ops_api.cli mcp-pending
  uv run python -m apps.ops_api.cli mcp-approve <bağlantı-id>
  uv run python -m apps.ops_api.cli mcp-reject  <bağlantı-id> --reason "<gerekçe>"

Kuyruk boşaltma (ADR-096; make jobs-drain / jobs-resume, yeni imajdan tek seferlik konteynerde):
  python -m apps.ops_api.cli jobs drain [--timeout <sn>]
  python -m apps.ops_api.cli jobs resume-schedules        # adlar stdin'den

Şablon değerlendirmesi kurulumu (H19): portal-api konteynerinde, derlem stdin'den tar olarak (make eval-setup):
  python -m apps.ops_api.cli eval-setup <kurum> <şablon> [--new-key | --remove]

Bağlama main.py gibi burada: somut adaptörleri bilen bir giriş noktası (ANAYASA §4).
"""
import argparse
import asyncio
import getpass
import socket
import sys
import tarfile
import uuid
from pathlib import Path
from types import SimpleNamespace

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from apps.ops_api.commands.jobs import run_jobs_command
from apps.ops_api.commands.realms import REALM_COMMANDS, run_realm_command
from apps.ops_api.config import get_operator_settings
from apps.ops_api.dependencies import (
    WORKFLOW_CLASSES,
    build_guardrail_sync,
    build_mcp,
    build_package_publisher,
    build_provisioning,
)
from apps.portal_api.adapters.studio_collection_usage import StudioCollectionUsage
from apps.portal_api.api.studio.template_export import render
from apps.portal_api.config import OpsSettings, get_ops_settings, get_portal_settings
from apps.portal_api.dependencies import assistant_roles, get_model_catalog, tenant_scope
from apps.portal_api.views.eval_setup_service import EvalSetupService
from apps.portal_api.wiring.jobs import build_model_reconciler
from hisar_core import durable
from hisar_core.db import make_engine
from hisar_core.drain import JOBS_DRAIN_TIMEOUT_S
from hisar_core.errors import AppError
from hisar_core.identity import Actor, Principal, Role
from hisar_core.limits import Limit, load_defaults
from hisar_core.objectstore import S3Bucket, S3Config
from hisar_core.ratelimit import RedisRateLimiter
from hisar_core.redis_client import redis_from_url
from modules.connections.adapters.pg_review_queue import PgOpsMcpQueue
from modules.inference.adapters.toml_catalog import catalog
from modules.knowledge.adapters.dbos_ingest_queue import DbosIngestQueue
from modules.knowledge.adapters.s3_raw import S3ObjectStore
from modules.knowledge.services.collection_archive import CollectionArchive
from modules.knowledge.services.collections_service import CollectionsService
from modules.knowledge.services.documents_service import DocumentsService
from modules.marketplace.adapters.package_files import load_package
from modules.platform.adapters.litellm_admin import LiteLLMAdmin
from modules.platform.adapters.pg_ops import PgOpsDirectory
from modules.platform.adapters.pg_signup_directory import PgTenantDirectory
from modules.platform.contract import TenantStatus
from modules.platform.services.api_keys import ApiKeysService
from modules.studio.adapters.catalog_files import load_catalog, load_skills
from modules.studio.domain.template_export import export_template
from modules.studio.services.archive import AssistantArchive
from modules.studio.services.definitions import AssistantDefinitionsService
from modules.studio.services.publishing import AssistantPublishingService

MODELS_HTTP_TIMEOUT_S = 20.0      # models-* komutları: LiteLLM yönetim ucu (kısa çağrılar)


def operator_identity() -> str:
    """Denetim kaydı için operatör: işletim sistemi kullanıcısı @ makine.

    Bilinen sınır (security Z12): bu kimlik makineye erişimi olan biri tarafından
    taklit edilebilir; güçlü kimlik 1.9'da yönetim makinesi + SSH/bastion kaydıyla.
    """
    # Kapsayıcıda (make, SG F1): makinedeki kullanıcı ve makine adı ayardan (HISAR_OPERATOR) gelir
    return get_operator_settings().hisar_operator or f"operator:{getpass.getuser()}@{socket.gethostname()}"


async def _mcp(args: argparse.Namespace, app_engine: AsyncEngine, ro_engine: AsyncEngine) -> int:
    """MCP bağlantı onayı (ADR-021): adresi ve kartı gözden geçir — bulut kartında veri dışarı çıkar."""
    queue = PgOpsMcpQueue(ro_engine)
    if args.command == "mcp-pending":
        rows = await queue.pending()
        for r in rows:
            print(f"{r['connection_id']}  {r['tenant_id']}  {r['created_at']:%Y-%m-%d %H:%M}  "
                  f"{r['hosting']:<9} {(r['catalog_slug'] or 'özel'):<14} {r['name'][:28]:<28} {r['url']}")
        print(f"\n{len(rows)} bekleyen bağlantı")
        return 0
    tenant_id = await queue.tenant_of(args.connection_id)
    if tenant_id is None:
        print("HATA: bağlantı bulunamadı", file=sys.stderr)
        return 1
    async with httpx.AsyncClient(timeout=get_operator_settings().ops_http_timeout_s) as http:
        reviewed = await build_mcp(http, app_engine).review(
            tenant_id, args.connection_id, approve=args.command == "mcp-approve", actor=operator_identity(),
            note=getattr(args, "reason", None))
    print(f"{reviewed.id}: {reviewed.status}")
    return 0


def _corpus() -> list[tuple[str, bytes]]:
    """stdin'deki tar → (dosya adı, içerik); yalnızca düz dosyalar, alt dizin yok."""
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as tar:
        return [(m.name.rsplit("/", 1)[-1], f.read()) for m in tar if m.isfile() and (f := tar.extractfile(m))]


async def _eval_setup(args: argparse.Namespace) -> int:
    """Portalın kendi servisleriyle (bağlama burada, main.py gibi); portal-api konteynerinin ortamıyla."""
    s = get_portal_settings()
    engine = make_engine()
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    entry = await PgTenantDirectory(sessions).by_org_alias(args.slug)
    if entry is None:
        await engine.dispose()
        print(f"HATA: kurum bulunamadı: {args.slug}", file=sys.stderr)
        return 1
    files = [] if args.remove else _corpus()
    defaults = load_defaults(s.limits_file)
    jobs = durable.make_client(instances=WORKFLOW_CLASSES)
    redis = redis_from_url(s.redis_url, decode_responses=True)
    bucket = S3Bucket(S3Config(s.objectstore_endpoint, s.documents_store_user, s.documents_store_secret or "",
                               s.objectstore_secure), s.documents_bucket)
    state = SimpleNamespace(sessions=sessions, limit_defaults=defaults, jobs_client=jobs)
    try:
        async with httpx.AsyncClient(timeout=get_operator_settings().ops_http_timeout_s) as http:
            scope, store, limiter = tenant_scope(state), S3ObjectStore(bucket), RedisRateLimiter(redis)
            skills = load_skills(s.catalog_dir / "skills")
            admin = LiteLLMAdmin(http, **s.litellm_admin_kwargs(), models=get_model_catalog())   # geçitten (F1.8)
            svc = EvalSetupService(
                CollectionsService(scope), DocumentsService(scope, store, DbosIngestQueue(jobs), limiter),
                AssistantDefinitionsService(scope, load_catalog(s.catalog_dir, defaults[Limit.TOOLS_PER_ASSISTANT]),
                                            skills, assistant_models=assistant_roles(get_model_catalog())),
                AssistantPublishingService(scope, skills),
                ApiKeysService(scope, admin, limiter), AssistantArchive(scope),
                CollectionArchive(scope, store, StudioCollectionUsage(scope)))
            actor = Principal(entry.tenant_id, Actor.USER, operator_identity(), Role.OWNER, ())
            if args.remove:
                print(f"{await svc.remove(actor, args.template)} kayıt silindi")
                return 0
            done = await svc.setup(actor, args.template, files, new_key=args.new_key)
        print(f"asistan: {done.assistant}  dokümanlar: {done.documents} hazır, {done.failed} başarısız")
        if done.key:
            print("EVAL_API_KEY (yalnızca bir kez gösterilir; infra/.env'e yaz):")
            print(done.key)
        else:
            print("Anahtar zaten var (infra/.env EVAL_API_KEY); yenisi için --new-key")
        return 0
    except AppError as exc:
        print(f"HATA [{exc.code}]: {exc.message}", file=sys.stderr)
        return 1
    except TimeoutError as exc:
        print(f"HATA: {exc}; ingest-worker çalışıyor mu? Aynı komutla yeniden dene", file=sys.stderr)
        return 1
    finally:
        await bucket.aclose()
        await redis.aclose()
        jobs.destroy()
        await engine.dispose()


async def _package_publish(args: argparse.Namespace) -> int:
    """Depodaki ajan paketini yayımla (MP adım 2): doğrula → açık anahtarla mühürle → katalog (`hisar_ops`)."""
    s = get_ops_settings()
    if not s.ops_database_url:
        print("HATA: OPS_DATABASE_URL gerekli (infra/.env)", file=sys.stderr)
        return 2
    folder = s.catalog_dir / "marketplace" / args.package
    ops_engine = make_engine(s.ops_database_url)
    try:
        source = load_package(folder, frozenset(load_skills(s.catalog_dir / "skills")))
        done = await build_package_publisher(ops_engine).publish(source, f"ops:{getpass.getuser()}")
        print(f">> {done.slug} v{done.version}: {'yayımlandı' if done.status == 'published' else 'içerik aynı'}"
              f" ({source.visibility}, {source.kind})")
        return 0
    except AppError as exc:
        print(f"HATA [{exc.code}]: {exc.message}", file=sys.stderr)
        return 1
    finally:
        await ops_engine.dispose()


# --- kurum asistanını şablon olarak dışa aktarma (SD eki, TL 2026-10-25): kurumun izniyle, gerekçe zorunlu ----------
# Portaldaki dışa aktarmayla aynı dönüşüm ve YAML; okuma kurumun kendi kapsamında (RLS), denetim kaydı kurumun kaydına
# operatör kimliği ve gerekçeyle. Asistan verilmezse kurumun asistanları listelenir.
async def assistant_export(tenant_slug: str, assistant_slug: str | None, reason: str, version: int | None,
                           out_dir: Path, operator: str) -> int:
    s = get_portal_settings()
    engine = make_engine()
    try:
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        entry = await PgTenantDirectory(sessions).by_org_alias(tenant_slug)
        if entry is None:
            print(f"HATA: kurum bulunamadı: {tenant_slug}")
            return 1
        defaults = load_defaults(s.limits_file)
        scope = tenant_scope(SimpleNamespace(sessions=sessions, limit_defaults=defaults, jobs_client=None))
        async with scope(entry.tenant_id) as uow:
            assistants = [a for a in await uow.assistants.list() if not getattr(a, "archived_at", None)]
            connections = await uow.mcp.list()
        if assistant_slug is None:
            for a in assistants:
                print(f"{a.slug:40} v{a.published_version or '-':<4} {a.name}")
            return 0
        found = next((a for a in assistants if a.slug == assistant_slug), None)
        if found is None:
            print(f"HATA: asistan bulunamadı: {assistant_slug}")
            return 1
        skills = frozenset(load_skills(s.catalog_dir / "skills"))
        actor = Principal(entry.tenant_id, Actor.USER, operator, Role.OWNER, ())
        assistant, definition, chosen = await AssistantPublishingService(scope, {}).export_source(
            actor, found.id, version, reason)
        cards = tuple(c.catalog_slug for c in connections if c.slug in definition.mcp and c.catalog_slug)
        out = export_template(assistant.slug, assistant.name, assistant.description, definition,
                              catalog_skills=skills, cards=cards, collections=len(assistant.collection_ids),
                              groups=len(assistant.allowed_groups), max_tools=defaults[Limit.TOOLS_PER_ASSISTANT])
        if str(out_dir) == "-":                  # kapsayıcıda: make çıktıyı makinedeki dosyaya yazar
            sys.stdout.write(render(out))
            print(f">> {assistant.slug}.yaml (sürüm {chosen or 'draft'}); kurumun denetim kaydına yazıldı",
                  file=sys.stderr)
            return 0
        path = out_dir / f"{assistant.slug}.yaml"
        await asyncio.to_thread(_write, path, render(out))
        print(f">> {path} (sürüm {chosen or 'draft'}); kurumun denetim kaydına yazıldı")
        return 0
    finally:
        await engine.dispose()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


async def _run(args: argparse.Namespace) -> int:
    if args.command == "assistant-export":
        return await assistant_export(args.slug, args.assistant, args.reason, args.version,
                                      Path(args.out), operator_identity())
    if args.command == "eval-setup":
        return await _eval_setup(args)
    if args.command == "package-publish":
        return await _package_publish(args)
    if args.command == "jobs":
        return await run_jobs_command(args)
    s = get_ops_settings()
    if not (s.ops_database_url and s.litellm_master_key):
        print("HATA: OPS_DATABASE_URL, LITELLM_MASTER_KEY gerekli (infra/.env)", file=sys.stderr)
        return 2
    app_engine, ro_engine = make_engine(), make_engine(s.ops_database_url)
    try:
        if args.command.startswith("mcp-"):
            return await _mcp(args, app_engine, ro_engine)
        if args.command in ("pending", "list"):
            return await _tenant_list(args, ro_engine)
        async with httpx.AsyncClient(timeout=MODELS_HTTP_TIMEOUT_S) as http:
            admin = LiteLLMAdmin(http, base_url=s.litellm_base_url, master_key=s.litellm_master_key,
                                 models=catalog(s.models_file, s.model_backend))
            if (done := await _gateway_command(args, http, app_engine, s, admin)) is not None:
                return done
            return await (run_realm_command if args.command in REALM_COMMANDS else _tenant_command)(
                args, http, app_engine, ro_engine)
    except AppError as exc:
        print(f"HATA [{exc.code}]: {exc.message}", file=sys.stderr)
        return 1
    finally:
        await app_engine.dispose()
        await ro_engine.dispose()


async def _tenant_list(args: argparse.Namespace, ro_engine: AsyncEngine) -> int:
    status = TenantStatus.PENDING_APPROVAL if args.command == "pending" else args.status
    rows = await PgOpsDirectory(ro_engine).list(TenantStatus(status) if status else None)
    # Taklidi yakalamak için: kısa ad + kurum adı + başvuranın e-posta alan adı (Z10)
    for r in rows:
        print(f"{r['slug']:<28} {r['status']:<17} {r['created_at']:%Y-%m-%d %H:%M}  "
              f"{(r['name'] or '')[:30]:<30} @{r['requester_email_domain'] or '?':<22} {r['tenant_id']}")
    print(f"\n{len(rows)} kayıt")
    return 0


async def _gateway_command(args: argparse.Namespace, http: httpx.AsyncClient, app_engine: AsyncEngine,
                           s: OpsSettings, admin: LiteLLMAdmin) -> int | None:   # LiteLLM işleri; değilse None
    if args.command == "models-sync":
        # Uzlaştırıcıyla aynı iş (H18): LiteLLM = katalog + güncel fiyat, katalog dışı model silinir,
        # kurum takımlarının izni ve indeksleme anahtarı katalogdaki adlara
        changes = await build_model_reconciler(http, app_engine, s).run()
        print(f"uzlaştırma: {changes} değişiklik (ayrıntı: model_reconcile_log); kurum modelleri → "
              f"{', '.join(catalog(s.models_file, s.model_backend).customer_names())}")
        return 0
    if args.command == "guardrails-sync":
        done = await build_guardrail_sync(http, app_engine).run()
        print(f"koruma uzlaştırması: {done.applied} kurum yeniden uygulandı, {done.removed} kurumun "
              f"koruyucusu silindi, {done.not_loaded} kurumun koruması yüklenemedi")
        return 1 if done.not_loaded else 0
    if args.command == "ingest-key":
        key = await admin.create_system_ingest_key()
        # Yalnızca kasaya (make ingest-key boruyla `bao_admin.py set SYSTEM_INGEST_KEY`'e verir; ADR-009
        # istisnası, docs/05); ekrana basılmaz
        if sys.stdout.isatty():
            print("HATA: anahtar ekrana basılmaz; make ingest-key kullan", file=sys.stderr)
            return 2
        sys.stdout.write(key)
        return 0
    return None


async def _tenant_command(args: argparse.Namespace, http: httpx.AsyncClient, app_engine: AsyncEngine,
                          ro_engine: AsyncEngine) -> int:
    svc, actor = build_provisioning(http, app_engine), operator_identity()
    if args.command == "limits-sync":
        # Kurumların team_tpm / team_rpm kısıtları → LiteLLM takımları (Y12); tek kurum ya da hepsi
        ids = [uuid.UUID(args.tenant)] if args.tenant else [
            r["tenant_id"] for r in await PgOpsDirectory(ro_engine).list()
            if r["status"] in (TenantStatus.ACTIVE.value, TenantStatus.SUSPENDED.value)]
        done = [i for i in ids if await svc.sync_team_limits(i)]
        print(f"{len(done)} kurum takımının hız sınırı eşitlendi (team_tpm, team_rpm)")
        return 0
    if args.command in ("approve", "resume"):
        t = await (svc.approve if args.command == "approve" else svc.resume)(args.slug, actor)
        note = " (kurum realm'i + LiteLLM takımı hazır, sahibe parola e-postası)" if args.command == "approve" else ""
        print(f"{t.slug}: {t.status}{note}")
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
    sub.add_parser("guardrails-sync", help="Koruma kuralları: kayıtlı ayar → LiteLLM; etkin olmayan kurumun "
                                           "koruyucusu silinir (KR)")
    sub.add_parser("models-sync", help="models.toml değişince takım model izinleri + indeksleme anahtarı (ADR-026)")
    se = sub.add_parser("realms-setup-email", help="parola belirleme e-postasını yeniden gönder (YT1)")
    se.add_argument("--tenant", required=True, help="kurum (kısa ad ya da kimlik)")
    se.add_argument("--user", required=True, help="üyenin e-posta adresi")
    rs = sub.add_parser("realms-sync", help="kurum realm'lerine şablonu ve izin kataloğunu uygula (YT1)")
    rs.add_argument("--tenant", help="yalnızca bu kurum (kısa ad ya da tenant_id)")
    sync = sub.add_parser("limits-sync", help="team_tpm / team_rpm kısıtlarını LiteLLM takımlarına yaz (Y12)")
    sync.add_argument("--tenant", help="yalnızca bu kurum (tenant_id); yoksa etkin ve askıdaki tüm kurumlar")
    sub.add_parser("mcp-pending", help="onay bekleyen MCP bağlantıları (ADR-021)")
    sub.add_parser("mcp-approve").add_argument("connection_id", type=uuid.UUID)
    mrej = sub.add_parser("mcp-reject")
    mrej.add_argument("connection_id", type=uuid.UUID)
    mrej.add_argument("--reason", required=True)
    ev = sub.add_parser("eval-setup", help="şablon değerlendirmesi: koleksiyon + asistan + anahtar (H19)")
    ev.add_argument("slug")
    ev.add_argument("template")
    mode = ev.add_mutually_exclusive_group()
    mode.add_argument("--new-key", action="store_true", help="anahtarı yeniden üret")
    mode.add_argument("--remove", action="store_true", help="kurulumu sil")
    exp = sub.add_parser("assistant-export", help="kurum asistanını katalog şablonu olarak (SD; kurumun izniyle)")
    exp.add_argument("slug")
    exp.add_argument("assistant", nargs="?", help="verilmezse kurumun asistanları listelenir")
    exp.add_argument("--reason", required=True, help="kurumun izni / gerekçe (kurumun denetim kaydına yazılır)")
    exp.add_argument("--version", type=int)
    exp.add_argument("--out", default="../catalog/gelen", help="çıktı dizini (gitignore'da)")
    sub.add_parser("package-publish", help="ajan paketini yayımla (MP): catalog/marketplace/<paket>").add_argument(
        "package")
    jobs = sub.add_parser("jobs", help="kuyruk boşaltma (ADR-096): drain, resume-schedules")
    jobs_cmd = jobs.add_subparsers(dest="jobs_command", required=True)
    drain = jobs_cmd.add_parser("drain", help="zamanlamaları duraklat, kuyruk boşalana kadar bekle")
    drain.add_argument("--timeout", type=float, default=JOBS_DRAIN_TIMEOUT_S, help="saniye (K7)")
    jobs_cmd.add_parser("resume-schedules", help="stdin'deki zamanlamaları sürdür ve etkin olduğunu doğrula")
    rej = sub.add_parser("reject")
    rej.add_argument("slug")
    rej.add_argument("--reason", required=True)
    return asyncio.run(_run(p.parse_args()))


if __name__ == "__main__":
    sys.exit(main())
