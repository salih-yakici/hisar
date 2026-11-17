"""Pazaryeri mühür anahtarları (MP MK2): `make marketplace-keys`.

Gizli anahtar (`MARKETPLACE_SEAL_KEY`) yalnızca kasada (SG F1, TL 2026-11-17: `hisar/shared`): yoksa rastgele üretilir
ve `bao_admin.py set` ile stdin'den kasaya yazılır; ekrana ve `.env`'e hiçbir koşulda düşmez. Açık anahtar
(`MARKETPLACE_SEAL_PUBLIC_KEY`, sır değil) ondan türetilip `infra/.env`'e yazılır. `.env`'de açık anahtar varsa gizli
anahtar zaten üretilmiştir: değiştirilmez (değişirse yayımlanmış paketler açılamaz: docs/18).
"""
from __future__ import annotations

import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

from hisar_core.sealedbox import public_key_of

INFRA = Path(__file__).resolve().parents[2] / "infra"
ENV = INFRA / ".env"
SECRET, PUBLIC = "MARKETPLACE_SEAL_KEY", "MARKETPLACE_SEAL_PUBLIC_KEY"


def _set(text: str, key: str, value: str) -> str:
    line = re.compile(rf"^{key}=.*$", re.M)
    return line.sub(f"{key}={value}", text) if line.search(text) else text.rstrip("\n") + f"\n{key}={value}\n"


def main() -> int:
    if not ENV.is_file():
        print("HATA: infra/.env yok (make init)", file=sys.stderr)
        return 1
    text = ENV.read_text(encoding="utf-8")
    m = re.search(rf"^{PUBLIC}=(\S+)", text, re.M)
    if m:
        print(f">> {PUBLIC} zaten var; gizli anahtar kasada, değiştirilmedi")
        return 0
    secret = secrets.token_hex(32)
    subprocess.run([sys.executable, str(INFRA / "openbao" / "bao_admin.py"), "set", SECRET], input=secret.encode(),
                   check=True, cwd=INFRA, env=dict(os.environ))
    public = public_key_of(secret)
    ENV.write_text(_set(text, PUBLIC, public), encoding="utf-8")
    ENV.chmod(0o600)
    print(f">> {SECRET} kasada (değer yazılmaz); {PUBLIC}={public}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
