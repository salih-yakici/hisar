"""Vekil günlüğü sayımı (GGI 4f; security kuralının destekleyici kanıtı): `make sandbox-browser-check`
`k8s_browser_check.py`'nin çıktısını dosyaya yazar, sonra bunu koşar. `vekil-penceresi <başlangıç> <bitiş> <deneme>`
satırındaki pencerede, kurumun `tenant_hint`'i (UUID'nin `hex[:8]`'i, agent_sessions) için iki vekil kopyasındaki
`egress.denied reason=method` sayısı deneme sayısından az olmamalı. Pencere satırı yoksa, kubectl hata verirse
(bir kopyanın günlüğü okunamazsa kubectl sıfırdan farklı çıkar) ya da sayı eksikse SAPMA ve çıkış kodu 1. Pencereye
pay eklenmez (agent-service ve küme aynı makinenin saatinde). Yalnızca standart kütüphane; kubectl k3s konteynerinin
içinden (`k8s_escape_check.py` deseni). Compose komutu `COMPOSE` ortam değişkeninden (make Makefile'ın `COMPOSE`'unu
geçirir; yoksa `docker compose --env-file .env -f compose.yml`), çağrı anında okunur.

Kullanım: python3 sandbox/egress_denials.py <kurum UUID> <denetim çıktısı dosyası>
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import uuid
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

WINDOW = "vekil-penceresi"                 # k8s_browser_check.py basar
KUBECTL_TIMEOUT_S = 120
_WINDOW_FIELDS = 4                         # ad, başlangıç, bitiş, deneme


def parse_window(text: str) -> tuple[datetime, datetime, int] | None:
    """Denetim çıktısındaki tek pencere satırı: (başlangıç, bitiş, deneme sayısı); yoksa ya da bozuksa None."""
    rows = [line.split() for line in text.splitlines() if line.startswith(f"{WINDOW} ")]
    if len(rows) != 1 or len(rows[0]) != _WINDOW_FIELDS:
        return None
    try:
        return datetime.fromisoformat(rows[0][1]), datetime.fromisoformat(rows[0][2]), int(rows[0][3])
    except ValueError:
        return None


def count_method_denials(lines: Iterable[str], hint: str, since: datetime, until: datetime) -> int:
    """`kubectl logs --prefix` satırları (`[pod/<ad>/<kapsayıcı>] {json}`): kurumun penceredeki `method` redleri."""
    count = 0
    for line in lines:
        body = line.split("] ", 1)[1] if line.startswith("[") and "] " in line else line
        try:
            event = json.loads(body)
            ts = datetime.fromisoformat(event["ts"])
        except (ValueError, TypeError, KeyError):
            continue
        if (isinstance(event, dict) and event.get("event") == "egress.denied" and event.get("reason") == "method"
                and event.get("tenant_hint") == hint and since <= ts <= until):
            count += 1
    return count


def denials_verdict(count: int, attempts: int) -> tuple[bool, str]:
    ok = count >= attempts
    return ok, f"{'tamam' if ok else 'SAPMA'}  vekil günlüğü: method reddi ≥ {attempts} ({count})"


def compose_exec() -> list[str]:
    """k3s konteynerinde komut öneki; compose komutu Makefile'ın `COMPOSE`'u (tek kaynak, bao_admin.py emsali)."""
    compose = shlex.split(os.environ.get("COMPOSE", "docker compose --env-file .env -f compose.yml"))
    return [*compose, "exec", "-T", "sandbox-k8s"]


def _read_logs(since: datetime) -> tuple[int, str]:
    """İki kopya birlikte (seçici); `--tail=-1`: seçiciyle kubectl varsayılan olarak pod başına 10 satır verir."""
    stamp = since.isoformat().replace("+00:00", "Z")
    try:
        r = subprocess.run([*compose_exec(), "kubectl", "-n", "sandbox-egress", "logs", "-l", "app=sandbox-egress",
                            "--prefix", "--tail=-1", f"--since-time={stamp}"],
                           capture_output=True, text=True, timeout=KUBECTL_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return 1, f"kubectl {KUBECTL_TIMEOUT_S} sn'de bitmedi"
    return r.returncode, r.stdout if r.returncode == 0 else r.stderr.strip()


def main(argv: list[str]) -> int:
    tenant, output = argv[1], Path(argv[2])
    window = parse_window(output.read_text())
    if window is None:
        print("SAPMA  vekil günlüğü: pencere satırı yok")
        return 1
    since, until, attempts = window
    code, logs = _read_logs(since)
    if code != 0:
        print(f"SAPMA  vekil günlüğü okunamadı (kubectl çıkışı {code}): {(logs.splitlines() or [''])[-1][:160]}")
        return 1
    ok, line = denials_verdict(count_method_denials(logs.splitlines(), uuid.UUID(tenant).hex[:8], since, until),
                               attempts)
    print(line)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
