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
  python -m apps.ops_api.cli eval-mode <şablon>   # anahtar stdin'den; çıktı yayındaki sürümün arama kipi (AKK)

Telefon numarası eşlemesi (TEL, ADR-106; `hisar_ops`, işlemi yapan operatör kimliği):
  python -m apps.ops_api.cli voice-phone assign <numara> <kurum-id> <asistan-id>
  python -m apps.ops_api.cli voice-phone list [--tenant <kurum-id>]
  python -m apps.ops_api.cli voice-phone disable <numara>

Giriş noktası: komut satırı, yönlendirme ve çıktı burada; komutların servis kurulumu `apps/ops_api/wiring/`
(sonuç döner, yazdırmaz), servis sağlayıcıları `apps/ops_api/dependencies.py` (ANAYASA §4).
"""
import argparse
import asyncio
import getpass
import socket
import sys
import tarfile
import uuid
from pathlib import Path

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine

from apps.ops_api.commands.jobs import run_jobs_command
from apps.ops_api.commands.realms import REALM_COMMANDS, run_realm_command
from apps.ops_api.commands.voice_phone import VOICE_PHONE_COMMAND, add_voice_phone_args, voice_phone
from apps.ops_api.config import OpsSettings, get_operator_settings, get_ops_settings
from apps.ops_api.dependencies import build_phone_numbers, build_provisioning
from apps.ops_api.wiring import templates
from apps.ops_api.wiring.eval_setup import eval_mode_service, eval_setup_service
from apps.ops_api.wiring.tenants import cleanup_guardrails, gateway_admin, review_mcp, sync_models, sync_team_limits
from hisar_core.db import make_engine
from hisar_core.drain import JOBS_DRAIN_TIMEOUT_S
from hisar_core.errors import AppError
from modules.connections.adapters.pg_review_queue import PgOpsMcpQueue
from modules.platform.adapters.litellm_admin import LiteLLMAdmin
from modules.platform.adapters.pg_ops import PgOpsDirectory
from modules.platform.contract import TenantStatus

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
    if args.command == "mcp-pending":
        rows = await PgOpsMcpQueue(ro_engine).pending()
        for r in rows:
            print(f"{r['connection_id']}  {r['tenant_id']}  {r['created_at']:%Y-%m-%d %H:%M}  "
                  f"{r['hosting']:<9} {(r['catalog_slug'] or 'özel'):<14} {r['name'][:28]:<28} {r['url']}")
        print(f"\n{len(rows)} bekleyen bağlantı")
        return 0
    reviewed = await review_mcp(app_engine, ro_engine, args.connection_id, approve=args.command == "mcp-approve",
                                actor=operator_identity(), note=getattr(args, "reason", None))
    if reviewed is None:
        print("HATA: bağlantı bulunamadı", file=sys.stderr)
        return 1
    print(f"{reviewed[0]}: {reviewed[1]}")
    return 0


def _corpus() -> list[tuple[str, bytes]]:
    """stdin'deki tar → (dosya adı, içerik); yalnızca düz dosyalar, alt dizin yok."""
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as tar:
        return [(m.name.rsplit("/", 1)[-1], f.read()) for m in tar if m.isfile() and (f := tar.extractfile(m))]


async def _eval_setup(args: argparse.Namespace) -> int:
    """Portalın kendi servisleriyle (bağlama `wiring/eval_setup.py`); portal-api konteynerinin ortamıyla."""
    try:
        async with eval_setup_service(args.slug, operator_identity()) as found:
            if found is None:
                print(f"HATA: kurum bulunamadı: {args.slug}", file=sys.stderr)
                return 1
            svc, actor = found
            if args.remove:
                print(f"{await svc.remove(actor, args.template)} kayıt silindi")
                return 0
            done = await svc.setup(actor, args.template, _corpus(), new_key=args.new_key)
    except AppError as exc:
        print(f"HATA [{exc.code}]: {exc.message}", file=sys.stderr)
        return 1
    except TimeoutError as exc:
        print(f"HATA: {exc}; ingest-worker çalışıyor mu? Aynı komutla yeniden dene", file=sys.stderr)
        return 1
    print(f"asistan: {done.assistant}  dokümanlar: {done.documents} hazır, {done.failed} başarısız")
    if done.key:
        print("EVAL_API_KEY (yalnızca bir kez gösterilir; infra/.env'e yaz):")
        print(done.key)
    else:
        print("Anahtar zaten var (infra/.env EVAL_API_KEY); yenisi için --new-key")
    return 0


async def _eval_mode(args: argparse.Namespace) -> int:
    """Ölçülen arama kipi (AKK K8; `evals/assistants/run_eval.py` okur): anahtar stdin'den — argümanda, çıktıda ve
    logda değil; kurum anahtardan, kip `eval-<şablon>` asistanının yayındaki sürümünden. Çıktı tek satır kip değeri."""
    key = sys.stdin.read().strip()
    if not key:
        print("HATA: anahtar stdin'den gelmedi (EVAL_API_KEY)", file=sys.stderr)
        return 1
    try:
        async with eval_mode_service(key, operator_identity()) as (svc, actor):
            mode = await svc.mode(actor, args.template)
    except AppError as exc:
        print(f"HATA [{exc.code}]: {exc.message}", file=sys.stderr)
        return 1
    print(mode.value)
    return 0


async def _package_publish(args: argparse.Namespace) -> int:
    """Depodaki ajan paketini yayımla (MP adım 2): doğrula → açık anahtarla mühürle → katalog (`hisar_ops`)."""
    if not get_ops_settings().ops_database_url:
        print("HATA: OPS_DATABASE_URL gerekli (infra/.env)", file=sys.stderr)
        return 2
    try:
        done = await templates.publish_package(args.package, f"ops:{getpass.getuser()}")
    except AppError as exc:
        print(f"HATA [{exc.code}]: {exc.message}", file=sys.stderr)
        return 1
    print(f">> {done.slug} v{done.version}: {'yayımlandı' if done.published else 'içerik aynı'}"
          f" ({done.visibility}, {done.kind})")
    return 0


async def _voice_phone(args: argparse.Namespace) -> int:
    """Telefon numarası eşlemesi (TEL, ADR-106): `hisar_ops` ile; işlemi yapan operatör kimliği (argüman değil)."""
    url = get_ops_settings().ops_database_url
    if not url:
        print("HATA: OPS_DATABASE_URL gerekli (infra/.env)", file=sys.stderr)
        return 2
    engine = make_engine(url)
    try:
        for line in await voice_phone(args, build_phone_numbers(engine), operator_identity()):
            print(line)
    except AppError as exc:
        print(f"HATA [{exc.code}]: {exc.message}", file=sys.stderr)
        return 1
    finally:
        await engine.dispose()
    return 0


# --- kurum asistanını şablon olarak dışa aktarma (SD eki, TL 2026-10-25): kurumun izniyle, gerekçe zorunlu ----------
# Asistan verilmezse kurumun asistanları listelenir; bağlama `wiring/templates.py`.
async def assistant_export(tenant_slug: str, assistant_slug: str | None, reason: str, version: int | None,
                           out_dir: Path, operator: str) -> int:
    try:
        if assistant_slug is None:
            for a in await templates.list_assistants(tenant_slug):
                print(f"{a.slug:40} v{a.published_version or '-':<4} {a.name}")
            return 0
        done = await templates.export_assistant(tenant_slug, assistant_slug, reason, version, operator)
    except templates.NotFoundError as exc:
        print(f"HATA: {exc.args[0]}")
        return 1
    if str(out_dir) == "-":                  # kapsayıcıda: make çıktıyı makinedeki dosyaya yazar
        sys.stdout.write(done.text)
        print(f">> {done.slug}.yaml (sürüm {done.version or 'draft'}); kurumun denetim kaydına yazıldı",
              file=sys.stderr)
        return 0
    path = out_dir / f"{done.slug}.yaml"
    await asyncio.to_thread(templates.write_template, path, done.text)
    print(f">> {path} (sürüm {done.version or 'draft'}); kurumun denetim kaydına yazıldı")
    return 0


async def _run(args: argparse.Namespace) -> int:
    if args.command == "assistant-export":
        return await assistant_export(args.slug, args.assistant, args.reason, args.version,
                                      Path(args.out), operator_identity())
    if args.command == "eval-setup":
        return await _eval_setup(args)
    if args.command == "eval-mode":
        return await _eval_mode(args)
    if args.command == "package-publish":
        return await _package_publish(args)
    if args.command == "jobs":
        return await run_jobs_command(args)
    if args.command == VOICE_PHONE_COMMAND:
        return await _voice_phone(args)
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
            admin = gateway_admin(http, s)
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
        changes, names = await sync_models(http, app_engine, s)
        print(f"uzlaştırma: {changes} değişiklik (ayrıntı: model_reconcile_log); kurum modelleri → {', '.join(names)}")
        return 0
    if args.command == "guardrails-sync":
        done = await cleanup_guardrails(http, s)
        print(f"eski kurum koruyucuları silindi: {done.guardrails} koruyucu, {done.policies} politika, "
              f"{done.attachments} bağ (KS)")
        return 0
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
    if args.command == "limits-sync":
        done = await sync_team_limits(http, app_engine, ro_engine, args.tenant)
        print(f"{done} kurum takımının hız sınırı eşitlendi (team_tpm, team_rpm)")
        return 0
    svc, actor = build_provisioning(http, app_engine), operator_identity()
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
    sub.add_parser("guardrails-sync", help="eski kurum koruyucularını (hisar-<kurum>, -sagla) ve politikalarını "
                                           "LiteLLM'den sil (KS, tek seferlik; yeniden uygulanabilir)")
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
    sub.add_parser("eval-mode", help="şablon değerlendirmesi: ölçülen arama kipi; anahtar stdin'den (AKK)"
                   ).add_argument("template")
    exp = sub.add_parser("assistant-export", help="kurum asistanını katalog şablonu olarak (SD; kurumun izniyle)")
    exp.add_argument("slug")
    exp.add_argument("assistant", nargs="?", help="verilmezse kurumun asistanları listelenir")
    exp.add_argument("--reason", required=True, help="kurumun izni / gerekçe (kurumun denetim kaydına yazılır)")
    exp.add_argument("--version", type=int)
    exp.add_argument("--out", default="../catalog/gelen", help="çıktı dizini (gitignore'da)")
    sub.add_parser("package-publish", help="ajan paketini yayımla (MP): catalog/marketplace/<paket>").add_argument(
        "package")
    add_voice_phone_args(sub.add_parser(VOICE_PHONE_COMMAND, help="telefon numarası → kurum ve asistan (TEL)"))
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
