"""Sessiz bağlantı denemesi (CAK, docs/17 › Zaman aşımı): WAF, veri gelmeyen bağlantıyı 4 dakika açık tutuyor mu?

WAF'ın DIŞINDAKİ bir makinede koşulur (sunucuda değil: istek WAF'tan geçmeli). Kod çalıştırması açık bir asistana aynı
anda iki istek atar; asistan art arda yaklaşık 55 saniyelik beş komut çalıştırır:

- akışsız `/v1/runs`: cevap bitene kadar hiç bayt gelmez; beklenen sessizlik 4 dakikanın üstünde,
- akışlı `/v1/runs`: iki veri arasındaki en uzun boşluk ölçülür, akışın sonuna kadar geldiğine bakılır.

Bağlantı daha erken kesilirse kaçıncı saniyede kesildiği yazılır. Model komutları birleştirip 4 dakikaya ulaşmazsa sonuç
"yetersiz"dir, geçmiş sayılmaz. Anahtar ekrana yazılmadan sorulur ya da HISAR_API_KEY'den okunur; basılmaz.

Kullanım: python3 infra/scripts/silent_stream_check.py https://<API adı> assistant:<asistan>
"""
from __future__ import annotations

import getpass
import http.client
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from http import HTTPStatus
from urllib.parse import urlsplit

SILENCE_S = 240.0
CLIENT_TIMEOUT_S = 900.0             # istemci kesmesin: kesen WAF mı görülsün
USAGE_ARGS = 3
COMMANDS = [f"sleep {s}; echo adim-{i}" for i, s in enumerate((55, 54, 56, 53, 57), 1)]
PROMPT = ("Bağlantı denemesi. run_code aracını language=bash ile BEŞ ayrı çağrıda, sırayla kullan; bir çağrı bitmeden "
          "sonrakini başlatma, komutları birleştirme ve değiştirme. Komutlar:\n" + "\n".join(COMMANDS)
          + "\nHepsi bitince yalnızca 'bitti' yaz.")


@dataclass
class Result:
    status: int = 0
    gap_s: float = 0.0
    total_s: float = 0.0
    body: bytes = b""
    broke: str | None = None


def call(base: str, key: str, model: str, *, stream: bool) -> Result:
    url, out, started = urlsplit(base), Result(), time.monotonic()
    last = started
    conn = http.client.HTTPSConnection(url.hostname or "", url.port, timeout=CLIENT_TIMEOUT_S)
    try:
        conn.request("POST", "/v1/runs", json.dumps({"model": model, "input": PROMPT, "stream": stream}),
                     {"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        response = conn.getresponse()
        out.status = response.status
        while True:
            out.gap_s, last = max(out.gap_s, time.monotonic() - last), time.monotonic()
            chunk = response.read1(65536)
            if not chunk:
                break
            out.body += chunk
        out.gap_s = max(out.gap_s, time.monotonic() - last)
    except (OSError, http.client.HTTPException) as exc:
        out.gap_s, out.broke = max(out.gap_s, time.monotonic() - last), type(exc).__name__
    finally:
        conn.close()
    out.total_s = time.monotonic() - started
    return out


def finished(result: Result, *, stream: bool) -> bool:
    """Cevap bizim servisten ve tam geldi mi (WAF'ın kendi hata sayfası ya da yarım akış değil)."""
    if result.broke or result.status != HTTPStatus.OK:
        return False
    if stream:
        return b"run.completed" in result.body
    try:
        return json.loads(result.body).get("status") == "completed"
    except (ValueError, AttributeError):
        return False


def verdict(label: str, result: Result, *, stream: bool) -> bool:
    detail = f"HTTP {result.status or 'yok'}, toplam {result.total_s:.0f} sn, en uzun sessizlik {result.gap_s:.0f} sn"
    if not finished(result, stream=stream):
        why = f"bağlantı koptu ({result.broke})" if result.broke else "cevap tamamlanmadı"
        print(f"SAPMA  {label}: {why}; {detail}")
        return False
    if not stream and result.gap_s < SILENCE_S:
        print(f"SAPMA  {label}: yetersiz, {SILENCE_S:.0f} sn sessizlik oluşmadı, yeniden koş; {detail}")
        return False
    print(f"tamam  {label}: {detail}")
    return True


def main(argv: list[str]) -> int:
    if len(argv) != USAGE_ARGS or not argv[1].startswith("https://"):
        print("kullanım: python3 infra/scripts/silent_stream_check.py https://<API adı> assistant:<asistan>")
        return 2
    key = os.environ.get("HISAR_API_KEY") or getpass.getpass("API anahtarı: ")
    print("İki istek atıldı; yaklaşık 5 dakika sürer.")
    with ThreadPoolExecutor(2) as pool:
        plain = pool.submit(call, argv[1], key, argv[2], stream=False)
        stream = pool.submit(call, argv[1], key, argv[2], stream=True)
        ok = [verdict("akışsız istek", plain.result(), stream=False),
              verdict("akışlı istek", stream.result(), stream=True)]
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
