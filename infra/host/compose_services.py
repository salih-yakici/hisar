"""Bir Compose profilindeki servis adları (window.sh `stop_app_services`, Makefile `down-app`; GH, ADR-096).

Compose servis adı verilmeden `stop` etkin bütün servisleri (profilsiz çekirdek dahil) durdurur; durdurma bu yüzden
adlarla yapılır, adlar Compose'un kendi çözümlediği modelden gelir. Girdi stdin'de, çıktı satır başına bir ad:

    docker compose … --profile app config --format json | python3 host/compose_services.py app

Girdi interpolasyonlu modeldir (`make up` ile aynı yükleme yolu; interpolasyonsuz yol Compose < 2.40.3'te kısa birim
satırındaki `${VAR:-x}:hedef` kalıbında düşer), `.env` değerlerini taşır: yalnızca adlar basılır, hata iletisi model
içeriğini basmaz.

Profilde servis yoksa çıkış 1 (boş adla `stop` her şeyi durdurur). Yalnızca stdlib (sunucuda uv gerekmez).
"""
from __future__ import annotations

import json
import sys


def profile_services(model: dict, profile: str) -> list[str]:
    """`profiles` alanında `profile` olan servisler, sıralı."""
    services = model.get("services") or {}
    return sorted(name for name, spec in services.items() if profile in ((spec or {}).get("profiles") or []))


def main(argv: list[str]) -> int:
    args = argv[1:]
    if len(args) != 1:
        print("kullanım: compose_services.py <profil>  (stdin: compose config --format json)", file=sys.stderr)
        return 2
    try:
        model = json.load(sys.stdin)
    except ValueError as exc:
        print(f"compose modeli okunamadı: {exc}", file=sys.stderr)
        return 1
    if not isinstance(model, dict):
        print("compose modeli nesne değil", file=sys.stderr)
        return 1
    names = profile_services(model, args[0])
    if not names:
        print(f"'{args[0]}' profilinde servis yok", file=sys.stderr)
        return 1
    print("\n".join(names))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
