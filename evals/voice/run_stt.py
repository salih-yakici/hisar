"""Ses PoC (0. aşama): STT ölçümü — Whisper (vLLM, OpenAI uyumlu /v1/audio/transcriptions).

Girdi: measure_tts.py'nin ürettiği WAV'lar (48 kHz ve telefon benzetimli 8 kHz) ve istenirse gerçek kayıtlar
(--recordings: aynı numaralı dosyalar, ör. 05-sayi.wav; 16 bit tek kanal). Ölçülen: kelime hata oranı (WER, Türkçe
normalleştirmeyle), kategori ve kaynak (48k / 8k / kayıt) başına; istek gecikmesi. TTS → STT turu sesin
anlaşılırlığını da ölçer: iki modelin hatası birlikte görünür, gerçek kayıtlar STT'yi tek başına gösterir.

    python3 evals/voice/run_stt.py --url http://<HOST_IP>:8006 --model hisar-whisper-large-v3-turbo
"""
from __future__ import annotations

import argparse
import json
import secrets
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))     # evals/: ortak ses yardımcıları

from voice_audio import percentile, sentences, wer  # noqa: E402

HERE = Path(__file__).resolve().parent


def transcribe(url: str, model: str, wav: bytes, timeout: float) -> tuple[str, float]:
    boundary = secrets.token_hex(12)
    parts = []
    for name, value in (("model", model), ("language", "tr"), ("response_format", "json")):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
                 "Content-Type: audio/wav\r\n\r\n".encode() + wav + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    request = urllib.request.Request(f"{url.rstrip('/')}/v1/audio/transcriptions", data=b"".join(parts),
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=timeout) as response:
        text = json.loads(response.read()).get("text", "")
    return text.strip(), (time.perf_counter() - started) * 1000


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--url", default="http://127.0.0.1:8006")
    parser.add_argument("--model", default="hisar-whisper-large-v3-turbo")
    parser.add_argument("--tts-dir", type=Path, default=HERE / "out" / "tts")
    parser.add_argument("--recordings", type=Path, help="gerçek kayıtlar (NN-kategori.wav)")
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--out", type=Path, default=HERE / "out" / "stt")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    sources = {"48k": ".48k.wav", "8k_telefon": ".8k.wav"}
    rows, errors = [], 0
    for i, (category, text) in enumerate(sentences(), 1):
        files = {name: args.tts_dir / f"{i:02d}-{category}{suffix}" for name, suffix in sources.items()}
        if args.recordings:
            files["kayit"] = args.recordings / f"{i:02d}-{category}.wav"
        for source, path in files.items():
            if not path.exists():
                continue
            try:
                hypothesis, ms = transcribe(args.url, args.model, path.read_bytes(), args.timeout)
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                errors += 1
                print(f"  HATA {path.name}: {type(exc).__name__}")
                continue
            rows.append({"n": i, "category": category, "source": source, "reference": text,
                         "hypothesis": hypothesis, "wer": round(wer(text, hypothesis), 3), "ms": round(ms)})

    by_source, by_category = defaultdict(list), defaultdict(list)
    for r in rows:
        by_source[r["source"]].append(r)
        by_category[(r["category"], r["source"])].append(r["wer"])
    mean = lambda xs: round(sum(xs) / len(xs), 3) if xs else float("nan")  # noqa: E731
    lines = [f"# STT ölçümü — {args.model}", "", "| Kaynak | Örnek | WER ort. | Gecikme p50 (ms) | Gecikme p95 (ms) |",
             "|---|---|---|---|---|"]
    for source, rs in by_source.items():
        ms = [r["ms"] for r in rs]
        lines.append(f"| {source} | {len(rs)} | {mean([r['wer'] for r in rs])} | "
                     f"{round(percentile(ms, 0.5))} | {round(percentile(ms, 0.95))} |")
    lines += ["", "| Kategori | Kaynak | WER ort. |", "|---|---|---|"]
    lines += [f"| {c} | {s} | {mean(v)} |" for (c, s), v in sorted(by_category.items())]
    worst = sorted(rows, key=lambda r: -r["wer"])[:8]
    lines += ["", "## En çok hata", ""]
    lines += [f"- [{r['source']}] WER {r['wer']}: \"{r['reference']}\" → \"{r['hypothesis']}\"" for r in worst]
    lines += ["", f"İstek hatası: {errors}. Hedef (docs/planlar/SES.md): 48 kHz WER ≤ 0,10, telefon 8 kHz ≤ 0,15; "
              "sayı / tarih kategorilerinde rakam ↔ yazı farkı WER'i şişirir, örneklere bakarak yorumla."]
    (args.out / "stt_report.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "stt_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
