"""Görüşme sonucu ölçümü (GS adım 6a, ADR-100; K7, K17): gerçek yol uçtan uca — iç kayıt ucu → voice-worker analizi →
dış okuma. Bilet ve voice-agent ölçülmez (şema gövdeyle verilir); ölçülen kesit raporda yazılı. İç koda import yok.

Koşu: `cd infra && make eval-voice-outcome` (önce `make eval-setup s=<ölçüm kurumu> t=hr-policy` → `.env`
`EVAL_API_KEY`). voice-service'in portu dışarı açık olmadığından istemci kodu konteynerde koşar: bu betik
`<EVAL_COMPOSE> exec -T voice-service python -c <istemci>` çağırır; anahtar ve set stdin'den JSON olarak gider (komut
satırında, ortamda ya da logda sır yok, §7.4; konteynerde dosya yazılmaz).

Ön koşullar: ölçüm kurumunda `voice_call_analysis` açık; kurulumda görüşme anahtarı kutusu var
(`VOICE_BATCH_KEY_SECRET` ya da kasa transit). İlk gönderilen `probe` dökümünde sonuç gelmezse betik durur. Kurumun saat
dilimi `EVAL_TIMEZONE` ile aynı olmalı (varsayılan Europe/Istanbul): göreli tarih ("haftaya cuma") koşu gününden o
dilimde somutlanır, analiz de günü kayıt anından alır. Ölçüm ayrı ölçüm kurumunda koşmalı: kayıtlar o kurumun
analitiğinde ve webhook'unda görünür.
"""
from __future__ import annotations

import json
import shlex
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from experiments import env

HERE = Path(__file__).resolve().parent
INFRA = HERE.parents[1] / "infra"
REPORTS = HERE.parent / "reports"
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
WAIT_S = 240                       # bir dökümün sonucu için üst süre (analiz kuyruğu + model)

# Konteynerde koşan istemci (httpx + stdlib; imajda var). stdin: {key, calls: [{assistant, body}], since, wait_s}.
CLIENT = r"""
import json, sys, time
import httpx
req = json.load(sys.stdin)
auth = {"Authorization": "Bearer " + req["key"]}
out = {}
with httpx.Client(base_url="http://127.0.0.1:8400", timeout=30) as c:
    for call in req["calls"]:
        r = c.post("/internal/voice/calls", json=call["body"], headers=auth)
        if r.status_code != 204:
            out[call["assistant"]] = {"error": f"kayıt {r.status_code}"}
    deadline = time.monotonic() + req["wait_s"]
    pending = [x["assistant"] for x in req["calls"] if x["assistant"] not in out]
    while pending and time.monotonic() < deadline:
        for a in list(pending):
            r = c.get("/v1/audio/calls/outcomes", params={"assistant": a, "since": req["since"]}, headers=auth)
            if r.status_code == 429 or r.status_code >= 500:
                continue                   # geçici: sonraki turda yeniden dene (süre dolarsa "sonuç yok")
            if r.status_code != 200:       # başka her ret hatadır; "sonuç yok" sayılmaz (ret dökümü yanlış geçmesin)
                out[a] = {"error": f"okuma {r.status_code}"}
                pending.remove(a)
                continue
            data = r.json().get("data", [])
            if data:
                out[a] = {"outcome": data[0]["outcome"]}
                pending.remove(a)
        time.sleep(5)
    for a in pending:
        out[a] = {"outcome": None}
print(json.dumps(out, ensure_ascii=False))
"""


def concrete(expected: Any, today: date) -> Any:
    """Göreli tarih beklentisi → somut `YYYY-AA-GG` (koşu günü, kurum dilimi)."""
    if not isinstance(expected, dict) or "relative" not in expected:
        return expected
    if expected["relative"] == "days":
        return (today + timedelta(days=int(expected["days"]))).isoformat()
    if expected["relative"] == "next_weekday":             # "haftaya cuma": gelecek haftanın cuması (bu haftanın değil)
        next_monday = today + timedelta(days=7 - today.weekday())
        return (next_monday + timedelta(days=WEEKDAYS.index(expected["weekday"]))).isoformat()
    raise ValueError(f"bilinmeyen göreli tarih: {expected}")


def validate(cases: dict) -> None:
    """Set doğrulaması: tam bir probe, beklentisi kayıt; her dökümde transcript ve expected."""
    probes = [c for c in cases["cases"] if c.get("probe")]
    if len(probes) != 1 or not probes[0].get("expect_record"):
        raise SystemExit("set: tam bir `probe: true` döküm olmalı ve beklentisi kayıt olmalı")
    for c in cases["cases"]:
        if not c.get("transcript") or "expected" not in c:
            raise SystemExit(f"set: {c.get('id')} dökümünde transcript ve expected gerekli")


def body(case: dict, assistant: str, schema: dict) -> dict:
    turns = [{"role": t["role"], "text": t["text"], "at_ms": i * 3000} for i, t in enumerate(case["transcript"])]
    return {"assistant": assistant, "duration_s": len(turns) * 3.0, "turns": len(turns), "end_reason": "client_left",
            "transcript": turns, "outcome": schema, "assistant_version": 1}


def run_client(compose: list[str], payload: dict) -> dict:
    proc = subprocess.run([*compose, "exec", "-T", "voice-service", "python", "-c", CLIENT], cwd=INFRA,
                          input=json.dumps(payload, ensure_ascii=False), capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise SystemExit(f"konteyner istemcisi hata verdi (çıkış {proc.returncode}); stderr:\n{proc.stderr[-2000:]}")
    return json.loads(proc.stdout.strip().splitlines()[-1])


def score(case: dict, got: dict | None, today: date) -> list[tuple[str, bool, str]]:
    """Alan başına (alan, doğru mu, not). Kayıt beklenmiyorsa sonuç görünmemeli (yanlış negatif sayılmaz)."""
    if not case["expect_record"]:
        return [("kayıt yok", got is None, "sonuç görünmemeli")]
    if got is None:
        return [(key, False, "sonuç gelmedi") for key in case["expected"]]
    rows = []
    for key, want in case["expected"].items():
        field = got.get(key) or {}
        ok = field.get("status") == want["status"]
        note = f"durum {field.get('status')} / beklenen {want['status']}"
        value = field.get("value")
        if ok and want["status"] == "ok":
            if "contains" in want or "contains_not" in want:
                text = str(value or "").lower()
                ok = all(w in text for w in want.get("contains", [])) and not any(
                    w in text for w in want.get("contains_not", []))
                note = f"metin: {value!r}"
            else:
                ok = value == concrete(want["value"], today)
                note = f"değer {value!r} / beklenen {concrete(want['value'], today)!r}"
        rows.append((key, ok, note))
    return rows


def report(cases: dict, results: dict, names: dict[str, str], today: date, model_note: str) -> str:
    lines = [f"# Görüşme sonucu ölçümü — {today.isoformat()}", "",
             "Ölçülen kesit: iç kayıt ucu → voice-worker analizi (gerçek model) → dış okuma; bilet ve voice-agent yok.",
             model_note, ""]
    total = correct = dates = dates_ok = failed = 0
    for case in cases["cases"]:
        got = results.get(names[case["id"]], {})
        if "error" in got:                 # hata paydaya yanlış olarak girer (özet şişmesin)
            lines += [f"## {case['id']} — HATA: {got['error']}", ""]
            total, failed = total + (len(case["expected"]) if case["expect_record"] else 1), failed + 1
            continue
        rows = score(case, got.get("outcome"), today)
        lines += [f"## {case['id']}{' (probe)' if case.get('probe') else ''}", f"_{case.get('note', '')}_", ""]
        for key, ok, note in rows:
            lines.append(f"- {'✓' if ok else '✗'} `{key}` — {note}")
            total, correct = total + 1, correct + ok
            want = case["expected"].get(key, {})
            if isinstance(want.get("value"), dict):
                dates, dates_ok = dates + 1, dates_ok + ok
        lines.append("")
    summary = f"**Alan doğruluğu:** {correct}/{total}" + (f" · **göreli tarih:** {dates_ok}/{dates}" if dates else "")
    lines[4:4] = [summary + f" · **hatalı döküm:** {failed}", ""]
    return "\n".join(lines)


def main() -> int:
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    validate(cases)
    key, compose = env("EVAL_API_KEY"), env("EVAL_COMPOSE")
    if not key or not compose:
        print("EVAL_API_KEY (make eval-setup; infra/.env) ve EVAL_COMPOSE (make eval-voice-outcome verir) gerekli",
              file=sys.stderr)
        return 2
    tz = ZoneInfo(env("EVAL_TIMEZONE", "Europe/Istanbul") or "Europe/Istanbul")
    started = datetime.now(tz)
    today, run = started.date(), started.strftime("%m%d%H%M")
    names = {c["id"]: f"eval-outcome-{run}-{i}" for i, c in enumerate(cases["cases"])}
    command, schema, since = shlex.split(compose), cases["schema"], started.isoformat()

    def payload(selected: list[dict], wait_s: int) -> dict:
        return {"key": key, "since": since, "wait_s": wait_s,
                "calls": [{"assistant": names[c["id"]], "body": body(c, names[c["id"]], schema)} for c in selected]}

    probe = [c for c in cases["cases"] if c.get("probe")]
    results = run_client(command, payload(probe, WAIT_S))
    first = results.get(names[probe[0]["id"]]) or {}
    if "error" in first:
        hint = (" — anahtar amaç taşımayan kurum API anahtarı olmalı (make eval-setup)"
                if first["error"].endswith((" 401", " 403")) else "")
        print(f"Sınama dökümü hata verdi: {first['error']}{hint}", file=sys.stderr)
        return 1
    if not first.get("outcome"):
        print("Sınama dökümünde sonuç gelmedi: kurumda görüşme analizi kapalı ya da anahtar kutusu yok "
              "(voice_call_analysis, VOICE_BATCH_KEY_SECRET).", file=sys.stderr)
        return 1
    rest = [c for c in cases["cases"] if not c.get("probe")]
    results |= run_client(command, payload(rest, WAIT_S))
    REPORTS.mkdir(exist_ok=True)
    out = REPORTS / f"{today.isoformat()}-voice-outcome.md"
    out.write_text(report(cases, results, names, today, f"Model rolü: strong (kurum ayarı); dilim {tz.key}."),
                   encoding="utf-8")
    print(f"Rapor: evals/reports/{out.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
