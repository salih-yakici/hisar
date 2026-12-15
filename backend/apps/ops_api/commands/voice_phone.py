"""Telefon numarası eşlemesi (TEL, ADR-106): operatör dahili numarayı bir kuruma ve o kurumun asistanına bağlar.

  python -m apps.ops_api.cli voice-phone assign <numara> <kurum-id> <asistan-id>
  python -m apps.ops_api.cli voice-phone list [--tenant <kurum-id>]
  python -m apps.ops_api.cli voice-phone disable <numara>

`hisar_ops` ile (OPS_DATABASE_URL): tabloyu yalnızca okur, yazma göç 0119'un fonksiyonlarıyla — asistan denetimi,
numara, işlem kaydı ve kurumun denetim kaydı tek işlemde. İşlemi yapan bileşimin operatör kimliğidir
(`cli.operator_identity`); argümanla verilemez (§7.17). Komut çıktı satırlarını döner, yazdırmaz (cli yazar).
"""
from __future__ import annotations

import argparse
from uuid import UUID

from modules.voice.contract import PhoneNumber, PhoneNumbers

VOICE_PHONE_COMMAND = "voice-phone"


def add_voice_phone_args(phone: argparse.ArgumentParser) -> None:
    """`voice-phone` alt komutları (cli `main` ana ayrıştırıcıya ekler)."""
    cmd = phone.add_subparsers(dest="phone_command", required=True)
    assign = cmd.add_parser("assign", help="numarayı kurumun asistanına ata (aynı kurumda yeniden atama açar)")
    assign.add_argument("number")
    assign.add_argument("tenant_id", type=UUID)
    assign.add_argument("assistant_id", type=UUID)
    cmd.add_parser("list", help="numaralar").add_argument("--tenant", type=UUID, help="yalnızca bu kurum")
    cmd.add_parser("disable", help="numarayı kapat (telefonda karşılanmaz)").add_argument("number")


def _line(n: PhoneNumber) -> str:
    return (f"{n.number:<16} {'açık' if n.enabled else 'kapalı':<7} {n.tenant_id}  {n.assistant_id}  "
            f"{n.updated_at:%Y-%m-%d %H:%M}  {n.id}")


async def voice_phone(args: argparse.Namespace, phones: PhoneNumbers, actor: str) -> list[str]:
    """Komutun kendisi; hata `AppError` olarak yükselir. `actor` bileşimden (operatör kimliği), argümandan değil."""
    if args.phone_command == "list":
        rows = await phones.list(args.tenant)
        return [*(_line(n) for n in rows), f"\n{len(rows)} numara"]
    if args.phone_command == "assign":
        done = await phones.assign(actor, args.number, args.tenant_id, args.assistant_id)
    else:
        done = await phones.disable(actor, args.number)
    return [f"{_line(done)}  (işlem kaydına ve kurumun denetim kaydına yazıldı)"]
