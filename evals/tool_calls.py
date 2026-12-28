"""Araç hakkı ölçüm boyutu (KDT3, docs/planlar/KDT3.md › Çözüm 1): `--tool-calls N` koşu başına araç çağrısı hakkını
(`agent_tool_calls_per_run`) yalnız bu ölçüm sürecinde değiştirir. Kullananlar `planning/run_planning.py` ve
`patterns/run_retrieval.py`.

`infra/limits.toml` yazılmaz ve kopyalanmaz: değer bellekte, ölçüm motorunun sınır okuyucusuna (`engine_bench.Limits`)
verilir; kurum ayarına ve ürün servislerine ulaşmaz, yarıda kesilen koşudan dosya kalmaz. Etkin hak bayraklı da
bayraksız da raporun başlığına ve saklanan `.json`'a (`tool_calls`) yazılır: iki koşu ancak hakları aynıysa
kıyaslanır (`regression.compare`). Bayrak ayrıca dosya ve Langfuse koşu adında durur (`-calls<N>`)."""
from __future__ import annotations

import argparse
from pathlib import Path

import regression
from engine_bench import AdjustedLimits, Limits

KEY = "agent_tool_calls_per_run"
FIELD = regression.CALLS        # saklanan dosyadaki alan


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


def effective(path: Path, calls: int | None) -> int:
    """Koşuda gerçekten geçerli olan hak: bayrak ya da `infra/limits.toml`'daki ürün değeri."""
    return Limits(limits(path, calls)).value(KEY)


def suffix(calls: int | None) -> str:
    """Dosya ve koşu adı eki; düşünme seviyesi ekinden sonra gelir."""
    return "" if calls is None else f"-calls{calls}"


def lines(calls: int | None) -> list[str]:
    """Raporun başlık satırı: koşunun etkin hakkı (`effective`)."""
    return [] if calls is None else [f"Araç hakkı (`{KEY}`): {calls}; öteki sınırlar `infra/limits.toml`'daki gibi."]
