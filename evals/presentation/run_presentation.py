"""Sunum ölçümü (OS adım 2, A2 kapısı): istek → model yapı JSON'u → sunum motoru → .pptx (+ HTML önizleme), sentetik
set (`requests.yaml`, 20 istek × 2 şablon = 40 öğe).

Geçerli dosya `presentation_check.check_deck` ölçütlerinin hepsiyle verilir; görsel kalite metin tabanlı yargıçla
(`judge_quality.md`, `judge` rolü, sıcaklık 0; K1) beş boyutta 1–5. Yargıç kalibre değilse (`labels.yaml`, sınama
etiketlerinde boyut başına kappa) görsel kalite bilgi satırıdır, A2 kapısı geçerli dosya oranıyla verilir. Eşikler
setin `accept` bölümünde (önerilen varsayılan).

Şablonlar ve logo koşu anında kurulur (`presentation_check.build_template`, `build_logo`); git'e ikili dosya girmez.
Şablon kuralları OS'nin kendi kopyasıdır: SM doğrulayıcısıyla sınanmadı, SM adım 15'te sınanır.

Motor çağrısı A2 bağlamasında (SM adım 15, ai-quality): koşucu motora bağlanır, HTML önizleme okunur, şablonlar SM'nin
yükleme yoluyla yüklenir, kalibrasyon etiketleri hazırlanır; `make eval-presentation` hedefini devops ekler. O zamana
kadar yalnızca `--dry-run` (set yüklenir ve doğrulanır, şablonlar kurulup kurallarla denetlenir; ağ yok).
Ölçüm sunucuda güçlü modelle (TL, sonda); veri seti `hisar-eval/presentation`.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

import presentation_check as pc
import yaml

HERE = Path(__file__).resolve().parent
SET_FILE = HERE / "requests.yaml"
LABELS = HERE / "labels.yaml"
JUDGE_FILE = HERE / "judge_quality.md"
DATASET = "hisar-eval/presentation"
PENDING = "motor bağlaması bekliyor: sunum motoru (SM docgen) çağrısı SM adım 15'te bağlanır"
CALIBRATION_DECKS = 30          # K2: TL ve bir ekip üyesi 30 desteyi bağımsız puanlar


def load_set(path: Path = SET_FILE) -> dict:
    """Seti yükler ve doğrular (bozuk örnek ValueError); `entries` istek × şablon öğeleridir."""
    spec = yaml.safe_load(path.read_text(encoding="utf-8"))
    pc.validate_set(spec)
    spec["entries"] = pc.items(spec)
    return spec


def load_labels(path: Path = LABELS) -> dict:
    labels = yaml.safe_load(path.read_text(encoding="utf-8"))
    pc.validate_labels(labels)
    return labels


def judge_template(path: Path = JUDGE_FILE) -> tuple[str, str]:
    """Yargıç istemi ve sürümü (başlık yorumu modele gitmez)."""
    head, _, body = path.read_text(encoding="utf-8").partition("-->")
    version = head.split("Sürüm:", 1)[1].split(".", 1)[0].strip() if "Sürüm:" in head else "?"
    return body.strip(), version


def dry_run(spec: dict, labels: dict, n: int) -> None:
    entries = spec["entries"][: n or None]
    kinds = Counter(e["kind"] for e in entries)
    charts = Counter(e["expect"]["chart"]["type"] for e in entries if e["expect"].get("chart"))
    accept = spec["accept"]
    print(f"Set presentation: {len(entries)} öğe ({len(spec['requests'])} istek × {len(spec['templates'])} şablon; "
          f"{', '.join(f'{k} {v}' for k, v in sorted(kinds.items()))}); grafikli öğe "
          f"{sum(charts.values())} ({', '.join(f'{k} {v}' for k, v in sorted(charts.items()))}).")
    for name in spec["templates"]:
        findings = pc.template_findings(pc.build_template(name))
        print(f"Şablon {name}: {'kurallara uyar' if not findings else '; '.join(findings)} "
              f"(logo {len(pc.build_logo(name))} bayt PNG).")
    print(f"Not: {pc.TEMPLATE_RULES_NOTE}.")
    print(f"Matris: kapı {len(entries)} öğe × r={accept['repeats']} = {len(entries) * accept['repeats']} motor çağrısı "
          f"(+ aynı sayıda yargıç çağrısı); kalibrasyon {CALIBRATION_DECKS} deste × r={accept['calibration_repeats']} "
          f"= {CALIBRATION_DECKS * accept['calibration_repeats']} yargıç çağrısı. Veri seti {DATASET}.")
    print(f"Motor: {PENDING} — koşmaz.")
    print("Kabul (önerilen varsayılan): " + ", ".join(f"{k}={v}" for k, v in accept.items()))
    print(f"Ölçütler: {', '.join(pc.CRITERIA)}; yargıç boyutları {', '.join(pc.DIMENSIONS)}.")
    print(f"Kalibrasyon etiketi: {len(labels.get('labels') or [])} satır (tohum {labels['seed']}, ayar payı "
          f"{labels['tune_share']}); yargıç istemi sürüm {judge_template()[1]}.")


def _parse(argv: list[str] | None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="Sunum ölçümü (OS adım 2)")
    ap.add_argument("-n", type=int, default=0, help="yalnızca ilk n öğe (hızlı deneme)")
    ap.add_argument("--dry-run", action="store_true",
                    help="seti yükle ve doğrula, şablonları kurup denetle, koşu matrisini bas; ağ yok")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse(argv)
    spec = load_set()
    labels = load_labels()
    if args.dry_run:
        dry_run(spec, labels, args.n)
        return 0
    print(PENDING, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
