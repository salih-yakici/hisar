"""Pazaryeri mühür anahtarları (MP MK2): `make marketplace-keys`.

`infra/.env`'de `MARKETPLACE_SEAL_KEY` yoksa (ya da yer tutucuysa) rastgele üretir; açık anahtarı ondan türetip
`MARKETPLACE_SEAL_PUBLIC_KEY` olarak yazar. Gizli değer hiçbir koşulda ekrana yazılmaz; açık anahtar sır değildir.
Var olan gizli anahtar değiştirilmez (değişirse yayımlanmış paketler açılamaz: docs/18).
"""
from __future__ import annotations

import re
import secrets
import sys
from pathlib import Path

from hisar_core.sealedbox import public_key_of

ENV = Path(__file__).resolve().parents[2] / "infra" / ".env"
SECRET, PUBLIC = "MARKETPLACE_SEAL_KEY", "MARKETPLACE_SEAL_PUBLIC_KEY"


def _set(text: str, key: str, value: str) -> str:
    line = re.compile(rf"^{key}=.*$", re.M)
    return line.sub(f"{key}={value}", text) if line.search(text) else text.rstrip("\n") + f"\n{key}={value}\n"


def main() -> int:
    if not ENV.is_file():
        print("HATA: infra/.env yok (make init)", file=sys.stderr)
        return 1
    text = ENV.read_text(encoding="utf-8")
    m = re.search(rf"^{SECRET}=(\S*)", text, re.M)
    secret = m.group(1) if m else ""
    if len(secret) < 32 or secret == "degistir":
        secret = secrets.token_hex(32)
        text = _set(text, SECRET, secret)
        print(f">> {SECRET} üretildi (değer yazılmaz)")
    public = public_key_of(secret)
    text = _set(text, PUBLIC, public)
    ENV.write_text(text, encoding="utf-8")
    ENV.chmod(0o600)
    print(f">> {PUBLIC}={public}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
