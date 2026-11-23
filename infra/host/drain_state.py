"""Kuyruk boşaltma ve bakım penceresinin ortak durum kaydı (update.sh, ADR-096): `infra/.drain-state.json`.

Kayıt iki şey taşır: güncellemede ilk derlemeden önce okunan `hisar-backend:local` imaj kimliği (tek kayıt; sonraki
derlemeler üzerine yazmaz, geri alma etiketi buna döndürür) ve boşaltmanın duraklattığı zamanlamalar. Sır yok.

    python3 host/drain_state.py --file <yol> record-image <imaj-kimliği>
    make -s jobs-drain | python3 host/drain_state.py --file <yol> add-schedules
    python3 host/drain_state.py --file <yol> image | schedules | show | delete
"""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _save(path: Path, state: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)                 # yarım yazılmış kayıt kalmasın


def record_image(path: Path, image: str) -> None:
    state = _load(path)
    if state.get("image"):            # tek kayıt: eski kimlik ilk derlemeden önce bir kez yazılır
        return
    _save(path, {**state, "image": image, "paused_schedules": state.get("paused_schedules", []),
                 "created_at": datetime.now(UTC).isoformat(timespec="seconds")})


def add_schedules(path: Path, lines: Iterable[str]) -> None:
    """`jobs drain`'in stdout'u: duraklatılan zamanlamalar tek JSON satırında, geldiği anda kayda (komut yarıda
    kesilse de geri alma onları sürdürür)."""
    for line in lines:
        try:
            names = json.loads(line).get("paused_schedules")
        except (ValueError, AttributeError):
            continue
        if isinstance(names, list):
            state = _load(path)
            known = state.get("paused_schedules", [])
            _save(path, {**state, "paused_schedules": known + [n for n in names if n not in known]})


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="drain_state")
    p.add_argument("--file", type=Path, required=True)
    p.add_argument("command", choices=["record-image", "add-schedules", "image", "schedules", "show", "delete"])
    p.add_argument("value", nargs="?")
    args = p.parse_args(argv)
    path: Path = args.file
    if args.command == "record-image":
        record_image(path, args.value)
    elif args.command == "add-schedules":
        add_schedules(path, iter(sys.stdin.readline, ""))
    elif args.command == "delete":
        path.unlink(missing_ok=True)
    else:
        state = _load(path)
        if args.command == "image":
            print(state.get("image", ""))
        elif args.command == "schedules":
            print("\n".join(state.get("paused_schedules", [])))
        else:
            print(f"imaj (geri alma etiketi): {state.get('image', '-')}")
            print(f"oluşturulma: {state.get('created_at', '-')}")
            print(f"duraklatılan zamanlamalar ({len(state.get('paused_schedules', []))}): "
                  f"{', '.join(state.get('paused_schedules', [])) or '-'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
