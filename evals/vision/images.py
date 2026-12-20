"""Görme setinin resimleri (GR adım 14): `cases.yaml` tanımından Pillow ile çizilir; dosya git'te durmaz, her koşuda
aynı tanımdan yeniden üretilir. Bütün içerik sentetiktir (kurgu kurum, kişi ve tutar); indirme yok.

Yerleşim kenar uzunluğuna oranlıdır: aynı tanım 1024 ve 2048 pikselde aynı görünür (jeton ve çok resim denemeleri).
Yazı tipi: `--font` ya da bilinen Türkçe harfli yazı tiplerinden ilki; hiçbiri yoksa Pillow'un gömülü yazı tipi ve
Türkçe harfler ASCII'ye çevrilir (rapor hangisinin kullanıldığını yazar; puanlama iki durumda da aynı katlamayla).

SME incelemesi için resimleri diske yazmak:

    cd backend && PYTHONPATH=.:../evals uv run python ../evals/vision/images.py <klasör>
"""
from __future__ import annotations

import argparse
import io
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FONTS = ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans.ttf",
         "/usr/share/fonts/TTF/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
         "/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial Unicode.ttf")
ASCII = str.maketrans("şŞğĞıİöÖüÜçÇâÂ₺", "sSgGiIoOuUcCaAT")
DEFAULT_SIZE = (1024, 768)
INK, MUTED, LINE, HEAD, ACCENT = (20, 24, 31), (95, 102, 115), (190, 196, 205), (232, 236, 242), (31, 78, 140)
PALETTE = ((31, 78, 140), (214, 120, 40), (60, 150, 90), (170, 60, 70), (120, 90, 170), (90, 160, 180))
GRID_STEPS = 4          # grafik ekseninde ara çizgi sayısı
ROW = 1.9               # satır yüksekliği / yazı boyu


@dataclass(frozen=True)
class Typeface:
    path: str | None    # None: Pillow'un gömülü yazı tipi (Türkçe harf yok → ASCII)

    @property
    def label(self) -> str:
        return Path(self.path).name if self.path else "Pillow gömülü (Türkçe harfler ASCII'ye çevrildi)"

    def font(self, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
        return ImageFont.truetype(self.path, size) if self.path else ImageFont.load_default(size=size)

    def text(self, value: object) -> str:
        return str(value) if self.path else str(value).translate(ASCII)


def find_typeface(explicit: str | None = None) -> Typeface:
    if explicit:
        if not Path(explicit).is_file():
            raise SystemExit(f"yazı tipi bulunamadı: {explicit}")
        return Typeface(explicit)
    return Typeface(next((p for p in FONTS if Path(p).is_file()), None))


class Canvas:
    """Kenara oranlı çizim: `u` temel birim (genişliğin 1/48'i), yazı boyu ondan."""

    def __init__(self, size: tuple[int, int], face: Typeface) -> None:
        self.w, self.h = size
        self.u = max(8, self.w // 48)
        self.img = Image.new("RGB", size, "white")
        self.d = ImageDraw.Draw(self.img)
        self.face = face

    def text(self, xy: tuple[float, float], value: object, scale: float = 1.0, fill=INK, anchor: str = "la") -> None:
        self.d.text(xy, self.face.text(value), font=self.face.font(int(self.u * scale)), fill=fill, anchor=anchor)

    def title(self, value: str) -> float:
        self.text((self.u * 2, self.u * 1.5), value, 1.4)
        return self.u * 4.5


def _table(c: Canvas, spec: dict) -> None:
    top = c.title(spec["title"])
    cols, rows = spec["columns"], spec["rows"]
    left, width = c.u * 2, c.w - c.u * 4
    row_h = min(c.u * ROW, (c.h - top - c.u) / (len(rows) + 1))
    col_w = width / len(cols)
    c.d.rectangle((left, top, left + width, top + row_h), fill=HEAD)
    for r, row in enumerate([cols, *rows]):
        y = top + r * row_h
        for i, cell in enumerate(row):
            c.text((left + i * col_w + c.u * 0.5, y + row_h / 2), cell, 0.9, anchor="lm")
        c.d.line((left, y + row_h, left + width, y + row_h), fill=LINE, width=max(1, c.u // 12))
    for i in range(len(cols) + 1):
        c.d.line((left + i * col_w, top, left + i * col_w, top + row_h * (len(rows) + 1)), fill=LINE)


def _axes(c: Canvas, top: float, peak: float) -> tuple[float, float, float, float]:
    left, right, bottom = c.u * 5, c.w - c.u * 2, c.h - c.u * 3
    for k in range(GRID_STEPS + 1):
        y = bottom - (bottom - top) * k / GRID_STEPS
        c.d.line((left, y, right, y), fill=LINE)
        c.text((left - c.u * 0.4, y), round(peak * k / GRID_STEPS), 0.7, MUTED, "rm")
    return left, right, bottom, top


def _bars(c: Canvas, spec: dict) -> None:
    top = c.title(spec["title"]) + c.u
    labels, values = spec["labels"], spec["values"]
    peak = spec.get("max") or max(values)
    left, right, bottom, top = _axes(c, top, peak)
    slot = (right - left) / len(values)
    for i, (label, value) in enumerate(zip(labels, values, strict=True)):
        x0 = left + i * slot + slot * 0.2
        y0 = bottom - (bottom - top) * value / peak
        c.d.rectangle((x0, y0, x0 + slot * 0.6, bottom), fill=PALETTE[0])
        c.text((x0 + slot * 0.3, bottom + c.u * 0.5), label, 0.8, anchor="ma")
        if spec.get("show_values", True):
            c.text((x0 + slot * 0.3, y0 - c.u * 0.3), value, 0.8, anchor="mb")


def _hbars(c: Canvas, spec: dict) -> None:
    top = c.title(spec["title"]) + c.u
    labels, values = spec["labels"], spec["values"]
    peak = spec.get("max") or max(values)
    left, right = c.u * 10, c.w - c.u * 5
    slot = (c.h - top - c.u * 2) / len(values)
    for i, (label, value) in enumerate(zip(labels, values, strict=True)):
        y0 = top + i * slot + slot * 0.2
        x1 = left + (right - left) * value / peak
        c.d.rectangle((left, y0, x1, y0 + slot * 0.6), fill=PALETTE[2])
        c.text((left - c.u * 0.5, y0 + slot * 0.3), label, 0.85, anchor="rm")
        c.text((x1 + c.u * 0.4, y0 + slot * 0.3), f"{spec.get('prefix', '')}{value}{spec.get('suffix', '')}", 0.85,
               anchor="lm")


def _line(c: Canvas, spec: dict) -> None:
    top = c.title(spec["title"]) + c.u * 1.5
    labels, values = spec["labels"], spec["values"]
    peak = spec.get("max") or max(values)
    left, right, bottom, top = _axes(c, top, peak)
    step = (right - left) / (len(values) - 1)
    points = [(left + i * step, bottom - (bottom - top) * v / peak) for i, v in enumerate(values)]
    c.d.line(points, fill=PALETTE[1], width=max(2, c.u // 6))
    r = c.u * 0.3
    for (x, y), label, value in zip(points, labels, values, strict=True):
        c.d.ellipse((x - r, y - r, x + r, y + r), fill=PALETTE[1])
        c.text((x, y - c.u * 0.6), value, 0.75, anchor="mb")
        c.text((x, bottom + c.u * 0.5), label, 0.75, anchor="ma")


def _pie(c: Canvas, spec: dict) -> None:
    top = c.title(spec["title"])
    size = min(c.w * 0.5, c.h - top - c.u * 2)
    x0, y0 = c.u * 3, top + c.u
    start = -90.0
    for i, value in enumerate(spec["values"]):
        end = start + 360 * value / 100
        c.d.pieslice((x0, y0, x0 + size, y0 + size), start, end, fill=PALETTE[i % len(PALETTE)], outline="white")
        start = end
    lx = x0 + size + c.u * 3
    for i, (label, value) in enumerate(zip(spec["labels"], spec["values"], strict=True)):
        y = y0 + i * c.u * 2.2
        c.d.rectangle((lx, y, lx + c.u, y + c.u), fill=PALETTE[i % len(PALETTE)])
        c.text((lx + c.u * 1.6, y + c.u / 2), f"{label}  %{value}", 1.0, anchor="lm")


def _window(c: Canvas, title: str) -> float:
    bar = c.u * 2.4
    c.d.rectangle((0, 0, c.w - 1, c.h - 1), outline=LINE, width=max(1, c.u // 8))
    c.d.rectangle((0, 0, c.w, bar), fill=ACCENT)
    c.text((c.u, bar / 2), title, 1.0, "white", "lm")
    for i in range(3):
        x = c.w - c.u * (1.5 + i * 1.6)
        c.d.ellipse((x - c.u * 0.45, bar / 2 - c.u * 0.45, x + c.u * 0.45, bar / 2 + c.u * 0.45), fill=HEAD)
    return bar + c.u * 1.5


def _switch(c: Canvas, x: float, y: float, *, on: bool) -> None:
    w, h = c.u * 2.6, c.u * 1.3
    c.d.rounded_rectangle((x, y - h / 2, x + w, y + h / 2), radius=h / 2, fill=PALETTE[2] if on else LINE)
    kx = x + w - h / 2 if on else x + h / 2
    c.d.ellipse((kx - h * 0.4, y - h * 0.4, kx + h * 0.4, y + h * 0.4), fill="white")


def _screen(c: Canvas, spec: dict) -> None:
    y = _window(c, spec["title"])
    scale, tabs = spec.get("scale", 1.0), spec.get("tabs", ())
    for line in spec.get("lines", ()):
        # liste satırı: hücreler `tabs` sütunlarında (genişliğe oran; terminal ve liste ekranları hizalı)
        for i, cell in enumerate(line if isinstance(line, list) else [line]):
            c.text((c.u * 1.5 + (tabs[i] if i else 0) * (c.w - c.u * 3), y), cell, scale)
        y += c.u * ROW * scale
    for label, on in spec.get("toggles", ()):
        mid = y + c.u
        c.text((c.u * 1.5, mid), label, 1.0, anchor="lm")
        _switch(c, c.w - c.u * 6, mid, on=on)
        y += c.u * 2.6
    x = c.u * 1.5
    for label in spec.get("buttons", ()):
        width = c.u * (len(label) * 0.6 + 2)
        c.d.rounded_rectangle((x, y, x + width, y + c.u * 2), radius=c.u // 3, outline=ACCENT, width=2)
        c.text((x + width / 2, y + c.u), label, 0.9, ACCENT, "mm")
        x += width + c.u


def _form(c: Canvas, spec: dict) -> None:
    y = c.title(spec["title"])
    label_w = c.u * 14
    for label, value in spec.get("fields", ()):
        c.text((c.u * 2, y + c.u), label, 0.9, MUTED, "lm")
        c.d.rectangle((c.u * 2 + label_w, y, c.w - c.u * 2, y + c.u * 2), outline=LINE, width=max(1, c.u // 12))
        c.text((c.u * 2.6 + label_w, y + c.u), value, 1.0, anchor="lm")
        y += c.u * 2.7
    for label, options in spec.get("checks", ()):
        c.text((c.u * 2, y + c.u * 0.6), label, 0.9, MUTED, "lm")
        x = c.u * 2 + label_w
        for name, checked in options:
            box = c.u * 1.2
            c.d.rectangle((x, y, x + box, y + box), outline=INK, width=max(1, c.u // 10))
            if checked:
                c.d.line((x, y, x + box, y + box), fill=INK, width=max(2, c.u // 6))
                c.d.line((x, y + box, x + box, y), fill=INK, width=max(2, c.u // 6))
            c.text((x + box + c.u * 0.5, y + box / 2), name, 0.9, anchor="lm")
            x += box + c.u * (len(name) * 0.55 + 2)
        y += c.u * 2.4
    for line in spec.get("footer", ()):
        c.text((c.u * 2, y + c.u * 0.5), line, spec.get("footer_scale", 0.8), MUTED)
        y += c.u * 1.6


DRAW = {"table": _table, "bars": _bars, "hbars": _hbars, "line": _line, "pie": _pie, "screen": _screen,
        "form": _form}


def render(image: dict, face: Typeface, size: tuple[int, int] | None = None, stamp: str | None = None) -> bytes:
    """Tanım → PNG baytı. `size` tanımdakini ezer (jeton ve çok resim denemeleri); `stamp` köşeye küçük işaret yazar:
    önbellek denemesinde resmin baytı öncekilerden farklı olsun (soğuk ilk tur)."""
    c = Canvas(tuple(size or image.get("size") or DEFAULT_SIZE), face)
    DRAW[image["draw"]](c, image)
    if stamp:
        c.text((c.w - c.u * 0.5, c.h - c.u * 0.5), f"#{stamp}", 0.6, MUTED, "rd")
    buf = io.BytesIO()
    c.img.save(buf, "PNG")
    return buf.getvalue()


def as_text(image: dict) -> str:
    """Resmin metin ikizi (MTP denemesi: aynı içerik resimsiz)."""
    lines = [image.get("title", "")]
    match image["draw"]:
        case "table":
            lines += [" | ".join(map(str, image["columns"])), *(" | ".join(map(str, r)) for r in image["rows"])]
        case "bars" | "hbars" | "line" | "pie":
            lines += [f"{label}: {value}" for label, value in zip(image["labels"], image["values"], strict=True)]
        case "screen":
            lines += [*("   ".join(map(str, x)) if isinstance(x, list) else x for x in image.get("lines", ())),
                      *(f"{label}: {'açık' if on else 'kapalı'}"
                                                 for label, on in image.get("toggles", ()))]
        case "form":
            lines += [f"{label}: {value}" for label, value in image.get("fields", ())]
            lines += [f"{label}: " + ", ".join(f"[{'x' if on else ' '}] {name}" for name, on in options)
                      for label, options in image.get("checks", ())]
            lines += list(image.get("footer", ()))
    return "\n".join(str(x) for x in lines)


def load_set(path: Path = HERE / "cases.yaml") -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser(description="Görme setinin resimlerini klasöre yazar (SME incelemesi)")
    ap.add_argument("out", type=Path)
    ap.add_argument("--font", help="yazı tipi dosyası (verilmezse bilinen yollardan ilki)")
    args = ap.parse_args()
    face = find_typeface(args.font)
    spec = load_set()
    args.out.mkdir(parents=True, exist_ok=True)
    for case in spec["cases"]:
        (args.out / f"{case['id']}.png").write_bytes(render(case["image"], face))
    print(f"{len(spec['cases'])} resim → {args.out} (yazı tipi: {face.label})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
