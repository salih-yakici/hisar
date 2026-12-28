"""Araç hakkı ölçüm boyutu (KDT3, docs/planlar/KDT3.md › Çözüm 1): `--tool-calls N` koşu başına araç çağrısı hakkını
(`agent_tool_calls_per_run`) yalnız bu ölçüm sürecinde değiştirir. Kullananlar `planning/run_planning.py` ve
`patterns/run_retrieval.py`.

`infra/limits.toml` yazılmaz ve kopyalanmaz: değer bellekte, ölçüm motorunun sınır okuyucusuna (`engine_bench.Limits`)
verilir; kurum ayarına ve ürün servislerine ulaşmaz, yarıda kesilen koşudan dosya kalmaz. Bayrak verilmezse boyut
yoktur: dosya adı, saklanan alanlar ve sınır bugünküyle aynı. Verilirse değer raporun başlığında, saklanan `.json`'da
(`tool_calls`), dosya ve Langfuse koşu adında (`-calls<N>`) durur."""
from __future__ import annotations

import argparse
from pathlib import Path

from engine_bench import AdjustedLimits

KEY = "agent_tool_calls_per_run"
FIELD = "tool_calls"            # saklanan dosyadaki alan


def positive(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("1 ya da daha büyük olmalı (0 üründe sınırsız demektir, ölçülmez)")
    return value


def add_argument(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("--tool-calls", type=positive, default=None, metavar="N",
                    help=f"koşu başına araç hakkı (`{KEY}`), yalnız bu ölçümde; limits.toml değişmez. Boş: ürün değeri")


def limits(path: Path, calls: int | None) -> Path | AdjustedLimits:
    """Motorun okuyacağı sınırlar; bayrak yoksa dosyanın kendisi."""
    return path if calls is None else AdjustedLimits(path, {KEY: calls})


def suffix(calls: int | None) -> str:
    """Dosya ve koşu adı eki; düşünme seviyesi ekinden sonra gelir."""
    return "" if calls is None else f"-calls{calls}"


def stored(calls: int | None) -> dict[str, int]:
    """Saklanan dosyaya eklenen alan."""
    return {} if calls is None else {FIELD: calls}


def lines(calls: int | None) -> list[str]:
    """Raporun başlık satırı."""
    return [] if calls is None else [f"Araç hakkı (`{KEY}`): {calls}, yalnız bu ölçümde (`--tool-calls`); öteki "
                                     "sınırlar `infra/limits.toml`'daki gibi."]
