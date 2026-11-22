"""Loki alarm kurallarının yerel denemesi (DZ1 B4): `make log-alarm-test`.

promtool Loki (LogQL) kurallarını test edemez; Loki'nin `-verify-config`'i kural dosyalarını yüklemez. Bu yüzden her
yeni / değişen kural için örnek satırlar yerel Loki'ye itilir (`make alarm-fire` kalıbı, `/loki/api/v1/push`), sonra
Loki ruler'ın `GET /prometheus/api/v1/alerts` ucunda beklenen alarmın pending / firing olduğu ve olmaması gerekenin
olmadığı denetlenir. Yalnızca yerel (127.0.0.1:3100, `make up-mon`); kural değerlendirmesi dakikada bir, bekleme en çok
4 dakika. Gruplanan kurallarda koşuya özgü etiket (realm / servis) kullanılır; gruplanmayan kural (PostgresErrorBurst)
koşudan önce zaten etkinse sonuç kanıt sayılmaz ve hata verilir. Yerelde Alertmanager'a da gider (Mailpit).

Yalnızca standart kütüphane; değer basılmaz, satırlar sentetiktir (içerik yok).
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.request

LOKI = os.environ.get("LOKI_URL", "http://127.0.0.1:3100")
WAIT_SECONDS = 240


def postgres(i: int) -> str:
    return f"2026-11-22 00:00:00.000 UTC [{1000 + i}] ERROR:  relation \"alarm_test_{i}\" does not exist"


# Her durum: (ad, akış etiketleri, satırlar, beklenen alarmlar, olmaması gereken alarmlar). Alarm: etiket alt kümesi.
CASES: list[tuple[str, dict, list[str], list[dict], list[dict]]] = [
    ("ErrorLogBurst: bir serviste 25 hata satırı",
     {"service": "alarm-test", "level": "error"},
     [json.dumps({"level": "error", "event": f"alarm.test {i}"}) for i in range(25)],
     [{"alertname": "ErrorLogBurst", "service": "alarm-test"}], []),
    ("PostgresErrorBurst: 60 Postgres hatası; ErrorLogBurst'e girmez",
     {"service": "postgres", "level": "error"},
     [postgres(i) for i in range(60)],
     [{"alertname": "PostgresErrorBurst"}],
     [{"alertname": "ErrorLogBurst", "service": "postgres"}]),
]


def push(labels: dict, lines: list[str]) -> None:
    now = time.time_ns()
    stream = {**labels, "env": os.environ.get("HISAR_ENV", "local")}
    body = {"streams": [{"stream": stream, "values": [[str(now + i), line] for i, line in enumerate(lines)]}]}
    req = urllib.request.Request(f"{LOKI}/loki/api/v1/push", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        if r.status not in (200, 204):
            raise SystemExit(f"HATA: Loki push {r.status}")


def active() -> list[dict]:
    with urllib.request.urlopen(f"{LOKI}/prometheus/api/v1/alerts", timeout=10) as r:
        alerts = json.load(r)["data"]["alerts"]
    return [{**a["labels"], "_state": a["state"]} for a in alerts if a["state"] in ("pending", "firing")]


def matches(alert: dict, want: dict) -> bool:
    return all(alert.get(k) == v for k, v in want.items())


def main() -> int:
    try:
        before = active()
    except OSError as exc:
        raise SystemExit(f"HATA: Loki ruler'a ulaşılamadı ({LOKI}; make up-mon): {exc}") from exc
    expected = [w for _, _, _, wants, _ in CASES for w in wants]
    stale = [w for w in expected if any(matches(a, w) for a in before)]
    for name, labels, lines, _, _ in CASES:
        push(labels, lines)
        print(f">> itildi: {name} ({len(lines)} satır)")
    deadline = time.monotonic() + WAIT_SECONDS
    found: list[dict] = []
    while time.monotonic() < deadline:
        now = active()
        found = [w for w in expected if any(matches(a, w) for a in now)]
        if len(found) == len(expected):
            break
        time.sleep(10)
    now = active()
    failures = 0
    for name, _, _, wants, unwanted in CASES:
        for w in wants:
            state = next((a["_state"] for a in now if matches(a, w)), None)
            ok = state is not None and w not in stale
            failures += not ok
            note = " (koşudan önce zaten etkindi: kanıt sayılmaz)" if w in stale else ""
            print(f"{'GEÇTİ' if ok else 'KALDI'}  {name}: {w} → {state or 'yok'}{note}")
        for w in unwanted:
            hit = any(matches(a, w) for a in now)
            failures += hit
            print(f"{'KALDI' if hit else 'GEÇTİ'}  {name}: olmamalı {w} → {'var' if hit else 'yok'}")
    print(f">> {len(CASES)} durum, {failures} hata")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
