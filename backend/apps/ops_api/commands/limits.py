"""Operatör aracı: kiracı kısıtlarını göster / değiştir (docs/11-kisitlar.md).

  make limits t=<tenant_id>                                       (ops-api kapsayıcısında:
  make limit-set t=<tenant_id> k=<anahtar> v=<değer> r="<kanıt>"   python -m apps.ops_api.commands.limits ...)
  make limit-reset t=<tenant_id> k=<anahtar> r="<gerekçe>"         # varsayılana dön

ops-api'nin kalıcı veritabanı kullanıcısıyla (SG F1.6, SR), kiracı bağlamında çalışır (RLS). Kurallar LimitsService'te:
2× sınırı, zorunlu gerekçe, audit_log. Platform varsayılanı burada DEĞİŞMEZ —
infra/limits.toml üzerinden PR ile.
"""
import argparse
import asyncio
import getpass
import os
import sys
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker

from hisar_core.config import get_settings
from hisar_core.db import make_engine, tenant_session
from hisar_core.errors import AppError
from hisar_core.limits import Limit, LimitsService, load_defaults
from hisar_core.limits.catalog import scope_of
from hisar_core.limits.pg_store import PgLimitStore


async def _run(args: argparse.Namespace) -> int:
    defaults = load_defaults(get_settings().limits_file)
    engine = make_engine()
    try:
        async with tenant_session(async_sessionmaker(engine), args.tenant_id) as s:
            svc = LimitsService(defaults, PgLimitStore(s))
            if args.command == "show":
                overrides = await PgLimitStore(s).overrides(args.tenant_id)
                for limit, value in (await svc.effective(args.tenant_id)).items():
                    mark = "*" if limit in overrides else " "
                    print(f"{mark} {limit.value:<28} {value:>12}  [{scope_of(limit)}]")
                print("\n* = kiracıya özel değer")
            elif args.command == "reset":
                old, new = await svc.reset(args.tenant_id, Limit(args.key), args.by, args.reason)
                print(f"{args.key}: {old} → {new} (platform varsayılanı; kiracı satırı silindi, audit_log'a yazıldı)")
            else:
                old = await svc.change(args.tenant_id, Limit(args.key), args.value, args.by, args.reason)
                print(f"{args.key}: {old} → {args.value}  (audit_log'a yazıldı)")
    except AppError as exc:
        print(f"HATA [{exc.code}]: {exc.message}", file=sys.stderr)
        return 1
    finally:
        await engine.dispose()
    return 0


def _operator() -> str:
    return os.environ.get("HISAR_OPERATOR") or getpass.getuser()      # kapsayıcıda makinedeki kullanıcı (make)


def main() -> int:
    p = argparse.ArgumentParser(prog="limits", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    show = sub.add_parser("show")
    show.add_argument("tenant_id", type=UUID)
    set_ = sub.add_parser("set")
    set_.add_argument("tenant_id", type=UUID)
    set_.add_argument("key", choices=[lim.value for lim in Limit])
    set_.add_argument("value", type=int)
    set_.add_argument("--reason", required=True, help="metrik kanıtı (zorunlu)")
    set_.add_argument("--by", default=_operator())
    reset = sub.add_parser("reset", help="kiracı değerini kaldır, platform varsayılanına dön")
    reset.add_argument("tenant_id", type=UUID)
    reset.add_argument("key", choices=[lim.value for lim in Limit])
    reset.add_argument("--reason", required=True)
    reset.add_argument("--by", default=_operator())
    return asyncio.run(_run(p.parse_args()))


if __name__ == "__main__":
    sys.exit(main())
