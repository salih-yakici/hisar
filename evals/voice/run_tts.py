"""Ses PoC (0. aşama): TTS ölçümü — VoxCPM2 (vLLM-Omni, OpenAI uyumlu /v1/audio/speech; akış SSE,
her `speech.audio.delta` olayında base64 PCM16).

Ölçülen: ilk sese gecikme (TTFA; telefonda asıl ölçüt), toplam süre, gerçek zamanlı oran (RTF = üretim süresi /
ses süresi), eşzamanlı istekte (1, 4, 8 …) TTFA p50 / p95 ve hata. Dinleme testi için her cümlenin 48 kHz ve telefon
benzetimli 8 kHz WAV'ı ile puanlama tablosu (dinleme.csv) yazılır. Yalnızca standart kütüphane.

    python3 evals/voice/run_tts.py --url http://<HOST_IP>:8007 --model hisar-voxcpm2 --concurrency 1,4,8
"""
from __future__ import annotations

import argparse
import base64
import csv
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))     # evals/: ortak ses yardımcıları

from voice_audio import duration_s, percentile, sentences, telephone, write_wav  # noqa: E402


@dataclass
class Result:
    category: str
    text: str
    ok: bool
    ttfa_ms: float = 0.0          # ilk ses parçasına kadar
    total_ms: float = 0.0
    audio_s: float = 0.0
    error: str = ""

    @property
    def rtf(self) -> float:
        return (self.total_ms / 1000) / self.audio_s if self.audio_s else float("nan")


def synthesize(url: str, model: str, text: str, timeout: float) -> tuple[bytes, float, float]:
    """Akışlı istek: (pcm, ttfa_ms, total_ms)."""
    body = json.dumps({"model": model, "input": text, "voice": "default", "stream": True,
                       "response_format": "pcm"}).encode()
    request = urllib.request.Request(f"{url.rstrip('/')}/v1/audio/speech", data=body,
                                     headers={"Content-Type": "application/json"})
    started = time.perf_counter()
    first, chunks = None, []
    with urllib.request.urlopen(request, timeout=timeout) as response:
        for line in response:  # SSE: "data: {json}" satırları; ses yalnızca audio.delta olaylarında
            if not line.startswith(b"data:"):
                continue
            event = json.loads(line[5:])
            if event.get("type") != "speech.audio.delta":
                continue
            if first is None:
                first = time.perf_counter()
            chunks.append(base64.b64decode(event["audio"]))
    ended = time.perf_counter()
    pcm = b"".join(chunks)
    if len(pcm) % 2:
        pcm = pcm[:-1]
    return pcm, ((first or ended) - started) * 1000, (ended - started) * 1000


def run_one(args, category: str, text: str, save: Path | None = None) -> Result:
    try:
        pcm, ttfa, total = synthesize(args.url, args.model, text, args.timeout)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return Result(category, text, False, error=f"{type(exc).__name__}: {exc}"[:200])
    if save is not None:
        write_wav(save.with_suffix(".48k.wav"), pcm, args.rate)
        write_wav(save.with_suffix(".8k.wav"), *telephone(pcm, args.rate))
    return Result(category, text, bool(pcm), ttfa, total, duration_s(pcm, args.rate), "" if pcm else "boş ses")


def summary(results: list[Result]) -> dict:
    ok = [r for r in results if r.ok]
    return {"requests": len(results), "errors": len(results) - len(ok),
            "ttfa_p50_ms": round(percentile([r.ttfa_ms for r in ok], 0.5)),
            "ttfa_p95_ms": round(percentile([r.ttfa_ms for r in ok], 0.95)),
            "rtf_p50": round(percentile([r.rtf for r in ok], 0.5), 3),
            "rtf_p95": round(percentile([r.rtf for r in ok], 0.95), 3)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--url", default="http://127.0.0.1:8007")
    parser.add_argument("--model", default="hisar-voxcpm2")
    parser.add_argument("--rate", type=int, default=48000, help="akışın örnekleme hızı (VoxCPM2: 48 kHz)")
    parser.add_argument("--concurrency", default="1,4,8", help="eşzamanlı istek düzeyleri, virgülle")
    parser.add_argument("--rounds", type=int, default=2, help="her düzeyde istek sayısı = düzey × tur")
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "out" / "tts")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    items = sentences()

    print("Isınma (ilk istekler derleme / önbellek maliyeti öder, ölçüme girmez)…")
    for _ in range(2):
        run_one(args, "isinma", items[0][1])

    print(f"Dinleme seti: {len(items)} cümle, tek tek")
    single = [run_one(args, c, t, args.out / f"{i:02d}-{c}") for i, (c, t) in enumerate(items, 1)]
    with open(args.out / "dinleme.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["dosya", "kategori", "cumle", "dogallik_1_5", "telaffuz_1_5", "telefonda_anlasilir_1_5", "not"])
        for i, (c, t) in enumerate(items, 1):
            w.writerow([f"{i:02d}-{c}.48k.wav / .8k.wav", c, t, "", "", "", ""])

    levels = {}
    for level in [int(x) for x in args.concurrency.split(",") if x.strip()]:
        jobs = [items[i % len(items)] for i in range(level * args.rounds)]
        print(f"Eşzamanlı {level}: {len(jobs)} istek")
        with ThreadPoolExecutor(max_workers=level) as pool:
            levels[level] = summary(list(pool.map(lambda job: run_one(args, *job), jobs)))

    report = {"model": args.model, "url": args.url, "single": summary(single), "concurrency": levels,
              "by_sentence": [asdict(r) | {"rtf": round(r.rtf, 3)} for r in single]}
    (args.out / "tts_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"# TTS ölçümü — {args.model}", "",
             "| Düzey | İstek | Hata | TTFA p50 (ms) | TTFA p95 (ms) | RTF p50 | RTF p95 |",
             "|---|---|---|---|---|---|---|"]
    for name, s in [("tek tek (dinleme seti)", report["single"])] + [(f"eşzamanlı {k}", v) for k, v in levels.items()]:
        lines.append(f"| {name} | {s['requests']} | {s['errors']} | {s['ttfa_p50_ms']} | {s['ttfa_p95_ms']} | "
                     f"{s['rtf_p50']} | {s['rtf_p95']} |")
    lines += ["", "RTF < 1: gerçek zamandan hızlı. Telefonda hedef: eşzamanlı 4'te TTFA p95 ≤ 500 ms "
              "(docs/planlar/SES.md).",
              "Dinleme: dinleme.csv'yi doldur (48 kHz ve telefon benzetimli 8 kHz dosyalarını dinleyerek)."]
    (args.out / "tts_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nÇıktı: {args.out}")


if __name__ == "__main__":
    main()
