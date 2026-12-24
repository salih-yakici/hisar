"""Görme setinin resimlerini diske yazar (GR adım 14, SME incelemesi); çizim `evals/vision_images.py`'de.

    cd backend && PYTHONPATH=.:../evals uv run python ../evals/vision/run_render.py <klasör>
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import vision_images as images


def main() -> int:
    ap = argparse.ArgumentParser(description="Görme setinin resimlerini klasöre yazar (SME incelemesi)")
    ap.add_argument("out", type=Path)
    ap.add_argument("--font", help="yazı tipi dosyası (verilmezse bilinen yollardan ilki)")
    args = ap.parse_args()
    face = images.find_typeface(args.font)
    spec = images.load_set()
    args.out.mkdir(parents=True, exist_ok=True)
    for case in spec["cases"]:
        (args.out / f"{case['id']}.png").write_bytes(images.render(case["image"], face))
    print(f"{len(spec['cases'])} resim → {args.out} (yazı tipi: {face.label})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
