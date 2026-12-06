#!/usr/bin/env python3
"""Model durumu süzgeci (ADR-026 eki, MY): models.toml'un ham `[vllm.models]` tablosunu okuyan GPU betiklerinin tek
yardımcısı. Yalnızca stdlib; GPU sunucusunda backend yok (katalog kuralları `make models` ve uygulama açılışında
backend'de denetlenir, burada yalnızca durum ayrımı).

  served   açık modeller (`state = "active"`, yazılmazsa açık): GPU'da çalışan; duman testi, izleme hedefi, tünel
  on_disk  açık + beklemede (`standby`), emekli hariç: ağırlığı diskte; indirme ve güvenlik duvarı (açılınca yeniden
           indirme ve güvenlik duvarı turu gerekmez)

Komut satırı (portlar boşlukla ayrılmış tek satır; `-` girdi borudan):

  python3 gpu/model_states.py ports served|on_disk [dosya|-]     # dosya yazılmazsa infra/models.toml
"""
from __future__ import annotations

import sys
import tomllib
from pathlib import Path

ACTIVE, STANDBY, RETIRED = "active", "standby", "retired"
STATES = (ACTIVE, STANDBY, RETIRED)
DEFAULT_FILE = Path(__file__).resolve().parent.parent / "models.toml"
USAGE = "kullanım: model_states.py ports served|on_disk [dosya|-]"


def state(key: str, model: dict) -> str:
    """Modelin durumu; bilinmeyen değer hata (sessizce açık ya da kapalı sayılmaz)."""
    value = model.get("state", ACTIVE)
    if value not in STATES:
        raise ValueError(f"{key}: bilinmeyen state {value!r} ({' | '.join(STATES)})")
    return value


def states_of(raw: dict) -> dict[str, str]:
    """Katalogdaki her modelin durumu: anahtar → state (seçilen anahtarın neden çalışmadığını söylemek için)."""
    return {key: state(key, m) for key, m in raw["vllm"]["models"].items()}


def _with(raw: dict, wanted: tuple[str, ...]) -> dict[str, dict]:
    return {key: m for key, m in raw["vllm"]["models"].items() if state(key, m) in wanted}


def served(raw: dict) -> dict[str, dict]:
    """GPU'da çalışan (açık) modeller: anahtar → ham blok."""
    return _with(raw, (ACTIVE,))


def on_disk(raw: dict) -> dict[str, dict]:
    """Ağırlığı diskte tutulan modeller (açık + beklemede): anahtar → ham blok."""
    return _with(raw, (ACTIVE, STANDBY))


SELECTORS = {"served": served, "on_disk": on_disk}


def main(argv: list[str]) -> int:
    if len(argv) not in (3, 4) or argv[1] != "ports" or argv[2] not in SELECTORS:
        print(USAGE, file=sys.stderr)
        return 2
    source = next(iter(argv[3:]), str(DEFAULT_FILE))
    try:
        text = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8")
        models = SELECTORS[argv[2]](tomllib.loads(text))
        ports = [str(m["port"]) for m in models.values()]
    except (OSError, tomllib.TOMLDecodeError, KeyError, TypeError, ValueError) as exc:
        print(f"model_states: {source} okunamadı: {exc}", file=sys.stderr)
        return 1
    print(" ".join(ports))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
