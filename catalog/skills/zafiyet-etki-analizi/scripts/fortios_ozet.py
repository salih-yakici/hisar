"""FortiGate yapılandırma yedeklerinden zafiyet etkisi özeti (Hisar zafiyet-etki-analizi skill'i; sandbox'ta, ağ yok).

Kullanım:
  python fortios_ozet.py input/yedekler.txt [input/diger.conf ...] [--etkilenen "7.4.0-7.4.2,7.2.0-7.2.6,6.0.*"]
                         [--json output/ozet.json]

Bir dosyada birden çok yedek olabilir: her yedek `#config-version=` satırıyla başlar. Cihaz başına sürüm, SSL-VPN
durumu, dinlediği arayüz, arayüzün internete (role wan) açık olup olmadığı ve web modu çıkarılır. `--etkilenen`
verilirse sürüm aralıklarıyla (uçlar dahil; `x.y.*` o dalın hepsi) karşılaştırılır ve cihaz sınıflanır:
  AÇIK RİSK                 etkilenen sürüm + SSL-VPN açık + internete açık arayüzde
  İÇ AĞDA AÇIK              etkilenen sürüm + SSL-VPN açık, yalnızca iç arayüzde
  ÖZELLİK KAPALI            etkilenen sürüm, SSL-VPN kapalı ya da dinlemiyor
  ETKİLENMİYOR              sürüm aralık dışında
Sayıları bu betik verir; elle sayma. Yalnızca standart kitaplık.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

VERSION = re.compile(r"^#config-version=([A-Z0-9-]+?)-(\d+\.\d+\.\d+)-FW", re.M)
SET = re.compile(r'^\s*set\s+(\S+)\s+(.*?)\s*$')
EDIT = re.compile(r'^\s*edit\s+"?([^"]+)"?\s*$')


def split_backups(text: str) -> list[str]:
    starts = [m.start() for m in re.finditer(r"^#config-version=", text, re.M)]
    return [text[a:b] for a, b in zip(starts, [*starts[1:], len(text)], strict=True)] if starts else []


def blocks(text: str, name: str) -> list[list[str]]:
    """`config <name>` ... `end` bloklarının satırları (iç içe config/end sayılır)."""
    lines, out, i = text.splitlines(), [], 0
    while i < len(lines):
        if lines[i].strip() == f"config {name}":
            depth, body, i = 1, [], i + 1
            while i < len(lines) and depth:
                s = lines[i].strip()
                depth += s.startswith("config ") - (s == "end")
                if depth:
                    body.append(lines[i])
                i += 1
            out.append(body)
        else:
            i += 1
    return out


def entries(body: list[str]) -> dict[str, dict[str, str]]:
    """`edit "ad"` ... `next` girdileri → {ad: {ayar: değer}}."""
    out: dict[str, dict[str, str]] = {}
    current: dict[str, str] | None = None
    for line in body:
        if m := EDIT.match(line):
            current = out.setdefault(m.group(1), {})
        elif line.strip() == "next":
            current = None
        elif current is not None and (m := SET.match(line)):
            current[m.group(1)] = m.group(2)
    return out


def settings(body: list[str]) -> dict[str, str]:
    return {m.group(1): m.group(2) for line in body if (m := SET.match(line))}


def names(value: str) -> list[str]:
    return re.findall(r'"([^"]+)"', value) or value.split()


def summarize(text: str) -> dict:
    m = VERSION.search(text)
    model, version = (m.group(1), m.group(2)) if m else ("?", "?")
    glob = next(iter(blocks(text, "system global")), [])
    hostname = settings(glob).get("hostname", "?").strip('"')
    interfaces = {}
    for body in blocks(text, "system interface"):
        interfaces.update(entries(body))
    ssl = next(iter(blocks(text, "vpn ssl settings")), None)
    ssl_on, listen = False, []
    if ssl is not None:
        s = settings(ssl)
        listen = names(s.get("source-interface", ""))
        ssl_on = s.get("status", "enable") != "disable" and bool(listen)
    wan = [i for i in listen if interfaces.get(i, {}).get("role") == "wan"]
    portals = {}
    for body in blocks(text, "vpn ssl web portal"):
        portals.update(entries(body))
    web = any(p.get("web-mode") == "enable" for p in portals.values())
    return {"cihaz": hostname, "model": model, "surum": version, "ssl_vpn": "açık" if ssl_on else "kapalı",
            "dinledigi_arayuz": ", ".join(listen) if ssl_on else "-", "internete_acik": "evet" if ssl_on and wan else
            "hayır", "web_modu": "açık" if ssl_on and web else "kapalı"}


def parse_ranges(spec: str) -> list[tuple[tuple[int, ...], tuple[int, ...]]]:
    out = []
    for part in filter(None, (p.strip() for p in spec.split(","))):
        if part.endswith(".*"):
            base = tuple(map(int, part[:-2].split(".")))
            out.append((base + (0,), base + (10**6,)))
        else:
            low, _, high = part.partition("-")
            out.append((tuple(map(int, low.split("."))), tuple(map(int, (high or low).split(".")))))
    return out


def classify(row: dict, ranges: list) -> str:
    try:
        v = tuple(map(int, row["surum"].split(".")))
    except ValueError:
        return "SÜRÜM OKUNAMADI"
    if not any(low <= v <= high for low, high in ranges):
        return "ETKİLENMİYOR"
    if row["ssl_vpn"] == "kapalı":
        return "ÖZELLİK KAPALI"
    return "AÇIK RİSK" if row["internete_acik"] == "evet" else "İÇ AĞDA AÇIK"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dosyalar", nargs="+")
    ap.add_argument("--etkilenen", default="")
    ap.add_argument("--json")
    a = ap.parse_args()
    rows = []
    for f in a.dosyalar:
        for backup in split_backups(Path(f).read_text(encoding="utf-8", errors="replace")):
            rows.append(summarize(backup))
    if not rows:
        print("Yedek bulunamadı (#config-version= satırı yok)", file=sys.stderr)
        return 1
    ranges = parse_ranges(a.etkilenen) if a.etkilenen else []
    cols = ["cihaz", "model", "surum", "ssl_vpn", "dinledigi_arayuz", "internete_acik", "web_modu"]
    if ranges:
        for r in rows:
            r["durum"] = classify(r, ranges)
        cols.append("durum")
    print("| " + " | ".join(cols) + " |")
    print("|" + "---|" * len(cols))
    for r in rows:
        print("| " + " | ".join(str(r[c]) for c in cols) + " |")
    print(f"\nToplam cihaz: {len(rows)}")
    if ranges:
        for state in ("AÇIK RİSK", "İÇ AĞDA AÇIK", "ÖZELLİK KAPALI", "ETKİLENMİYOR", "SÜRÜM OKUNAMADI"):
            if n := sum(r["durum"] == state for r in rows):
                print(f"{state}: {n}")
        print(f"Etkilenen sürümde: {sum(r['durum'] not in ('ETKİLENMİYOR', 'SÜRÜM OKUNAMADI') for r in rows)}")
    if a.json:
        Path(a.json).parent.mkdir(parents=True, exist_ok=True)
        Path(a.json).write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
