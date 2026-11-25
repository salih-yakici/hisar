#!/usr/bin/env python3
"""Hazır sesleri üretir (SES, TL 2026-11-09): VoxCPM2'nin ses tasarımıyla (metnin başında parantez içinde tarif)
her ses için birkaç deneme; dinleyip seçilen deneme kataloğa örnek kayıt olarak girer (catalog/voices/samples/ +
YAML). Sesler yapay, kimsenin sesi değil; rıza gerekmez. Yalnızca standart kütüphane (sunucuda uv gerekmez).

  # 1) Denemeleri üret (Hisar'ın kendi ses API'sinden; anahtar ortamdan, ekrana yazılmaz):
  export HISAR_TTS_KEY=...           # kurumun API anahtarı (tts izinli)
  python3 infra/scripts/preset-voices.py generate --api https://api.bulutpark.cloud --attempts 3
  #    → preset-voices/<ad>-<n>.wav  (dinle: hangisi iyi?)

  # 2) Seçilenleri kataloğa al (WAV + YAML yazar; commit ve güncelleme sonra):
  python3 infra/scripts/preset-voices.py select ebru=2 emre=1 duru=3

Parantez okunuyorsa (ses tarifi seslendiriliyorsa) tarif modele ulaşmıyor demektir: seçim yapma, TL'ye bildir.
Türkçe tarif işe yaramazsa `--english` ile İngilizce tarif denenir; okunan metin Türkçe kalır.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "catalog" / "voices"
OUT = Path("preset-voices")

# ad → (görünen ad, tını, etiketler, açıklama, Türkçe tarif, İngilizce tarif)
VOICES = {
    "ebru": ("Ebru", "female", ["call_center"], "Sıcak, sakin; çağrı merkezi karşılaması",
             "Otuzlu yaşlarda bir kadın, sıcak, sakin ve güven veren bir ses",
             "A woman in her thirties, warm, calm and reassuring voice"),
    "duru": ("Duru", "female", ["announcement"], "Net, açık; duyuru ve bilgilendirme",
             "Genç bir kadın, net, anlaşılır ve canlı bir ses",
             "A young woman, clear, articulate and bright voice"),
    "zeynep": ("Zeynep", "female", ["narration"], "Yumuşak, akıcı; anlatım ve eğitim",
               "Orta yaşlı bir kadın, yumuşak, akıcı ve dingin bir anlatıcı sesi",
               "A middle-aged woman, soft, fluent and serene narrator voice"),
    "emre": ("Emre", "male", ["call_center"], "Kurumsal, güven veren; çağrı merkezi",
             "Otuzlu yaşlarda bir erkek, tok, kurumsal ve güven veren bir ses",
             "A man in his thirties, deep, professional and trustworthy voice"),
    "mert": ("Mert", "male", ["announcement"], "Net, enerjik; duyuru",
             "Genç bir erkek, net, enerjik ve anlaşılır bir ses",
             "A young man, clear, energetic and articulate voice"),
    "can": ("Can", "male", ["narration"], "Sakin, olgun; anlatım",
            "Orta yaşlı bir erkek, sakin, olgun ve sıcak bir anlatıcı sesi",
            "A middle-aged man, calm, mature and warm narrator voice"),
}
TEXT = ("Merhaba, Hisar'a hoş geldiniz. Size nasıl yardımcı olabilirim? Talebinizi dinliyorum; gerekirse sizi hemen "
        "ilgili ekibe aktarabilirim. Bugün hava çok güzel, toplantımız saat üçte başlayacak.")


def generate(args: argparse.Namespace) -> None:
    key = os.environ.get("HISAR_TTS_KEY")
    if not key:
        sys.exit("HISAR_TTS_KEY ortam değişkeni gerekli (kurumun tts izinli API anahtarı)")
    OUT.mkdir(exist_ok=True)
    for name, (label, _, _, _, tr, en) in VOICES.items():
        prompt = en if args.english else tr
        for n in range(1, args.attempts + 1):
            body = json.dumps({"input": f"({prompt}){TEXT}", "normalize": False, "response_format": "wav"}).encode()
            request = urllib.request.Request(f"{args.api.rstrip('/')}/v1/audio/speech", data=body, method="POST",
                                             headers={"Authorization": f"Bearer {key}",
                                                      "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(request, timeout=180) as response:
                    (OUT / f"{name}-{n}.wav").write_bytes(response.read())
            except urllib.error.HTTPError as exc:
                sys.exit(f"{label} {n}: HTTP {exc.code} — {exc.read()[:300].decode(errors='replace')}")
            print(f"{label} {n}: {OUT / f'{name}-{n}.wav'}")
    print("\nDinle, her ses için en iyi denemeyi seç:  python3 infra/scripts/preset-voices.py select ebru=2 emre=1 …")


def pick(args: argparse.Namespace) -> None:
    (CATALOG / "samples").mkdir(exist_ok=True)
    for choice in args.choices:
        match = re.fullmatch(r"([a-z]+)=(\d+)", choice)
        if not match or match.group(1) not in VOICES:
            sys.exit(f"anlaşılmadı: {choice!r} (ör. ebru=2; sesler: {', '.join(VOICES)})")
        name, n = match.group(1), match.group(2)
        source = OUT / f"{name}-{n}.wav"
        if not source.is_file():
            sys.exit(f"deneme yok: {source}")
        label, gender, tags, description, _, _ = VOICES[name]
        shutil.copyfile(source, CATALOG / "samples" / f"{name}.wav")
        (CATALOG / f"{name}.yaml").write_text(
            "# Hazır ses (SES): VoxCPM2 ses tasarımıyla üretilmiş yapay ses; örnek ilk kullanımda modelin ses kayıt\n"
            "# defterine yüklenir (infra/scripts/preset-voices.py).\n"
            f"id: {name}\nname: {label}\ndescription: {description}\ntags: [{', '.join(tags)}]\nlanguage: tr\n"
            f"family: voxcpm\nengine_voice: hp{name}\ngender: {gender}\nsample: samples/{name}.wav\n",
            encoding="utf-8")
        print(f"{label}: catalog/voices/{name}.yaml + samples/{name}.wav")
    print("\nSonra: commit (TL onayıyla) ve güncelleme; sesler Ses Stüdyosu'nda ve /v1/audio/voices'ta görünür.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate", help="her ses için denemeleri üret")
    gen.add_argument("--api", default=os.environ.get("HISAR_API_URL", "https://api.bulutpark.cloud"))
    gen.add_argument("--attempts", type=int, default=3)
    gen.add_argument("--english", action="store_true", help="tarif İngilizce (metin yine Türkçe)")
    gen.set_defaults(run=generate)
    sel = sub.add_parser("select", help="seçilen denemeleri kataloğa al")
    sel.add_argument("choices", nargs="+", help="ad=deneme, ör. ebru=2")
    sel.set_defaults(run=pick)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
