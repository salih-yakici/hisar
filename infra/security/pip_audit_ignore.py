"""pip-audit istisna dosyası (DZ3 C9): `pip-audit-ignore.txt` → `--ignore-vuln` argümanları.

Satır biçimi `<kimlik> <bitiş YYYY-AA-GG> <gerekçe>`; gerekçesiz, biçimsiz ya da bitiş tarihi geçmiş satır hatadır
(CI'daki tarama da backend testi de aynı işlevle denetler). Çıktı: boşlukla ayrılmış argümanlar (pip-audit.sh okur).
"""
from __future__ import annotations

import datetime as dt
import re
import sys
from dataclasses import dataclass
from pathlib import Path

IGNORE_FILE = Path(__file__).resolve().parent / "pip-audit-ignore.txt"
LINE = re.compile(r"(?P<id>(PYSEC|GHSA|CVE)-[0-9A-Za-z-]+)\s+(?P<until>\d{4}-\d{2}-\d{2})\s+(?P<reason>\S.*)")


@dataclass(frozen=True)
class Exemption:
    vuln_id: str
    until: dt.date
    reason: str


def parse(text: str) -> list[Exemption]:
    out: list[Exemption] = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = LINE.fullmatch(line)
        if not m:
            raise ValueError(f"satır {number}: '<kimlik> <YYYY-AA-GG> <gerekçe>' biçiminde değil")
        out.append(Exemption(m["id"], dt.date.fromisoformat(m["until"]), m["reason"]))
    ids = [e.vuln_id for e in out]
    if len(ids) != len(set(ids)):
        raise ValueError("aynı kimlik iki kez")
    return out


def expired(exemptions: list[Exemption], today: dt.date) -> list[str]:
    return [f"{e.vuln_id} ({e.until})" for e in exemptions if e.until < today]


def main() -> int:
    exemptions = parse(IGNORE_FILE.read_text(encoding="utf-8"))
    late = expired(exemptions, dt.datetime.now(dt.UTC).date())
    if late:
        print(f"HATA: bitiş tarihi geçmiş pip-audit istisnası: {', '.join(late)}", file=sys.stderr)
        return 1
    print(" ".join(f"--ignore-vuln {e.vuln_id}" for e in exemptions))
    return 0


if __name__ == "__main__":
    sys.exit(main())
