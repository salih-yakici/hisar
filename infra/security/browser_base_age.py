"""Tarayıcı tabanının yaşı (TAR, ADR-078 ek 2): gecelik iş (`security-nightly.yml` › own-images) koşar. Trivy Chromium'u
raporlamaz; taban `MAX_AGE_DAYS` günden eskiyse ya da tarihi okunamazsa (gelecek tarih dahil) çıkış 1. En az 14 gün
kuralını (§7.14) denetlemez: yükseltme planında elle bakılır. Taban ve özeti
`infra/sandbox/browser/Dockerfile`'dan okunur, tarih `docker buildx imagetools inspect` ile (katman inmez).
Yalnızca standart kütüphane."""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

DOCKERFILE = Path(__file__).resolve().parents[1] / "sandbox" / "browser" / "Dockerfile"
MAX_AGE_DAYS = 45
INSPECT_TIMEOUT_S = 120
_FROM = re.compile(r"^\s*FROM\s+(.+?)\s*$", re.MULTILINE | re.IGNORECASE)
_PINNED = re.compile(r"\S+@sha256:[0-9a-f]{64}")


class UnreadableError(Exception):
    """Taban ya da tarihi okunamadı: yaş bilinmeden denetim geçmiş sayılmaz."""


def base_image(dockerfile: str) -> str:
    found = _FROM.findall(dockerfile)
    if len(found) != 1 or not _PINNED.fullmatch(found[0]):
        raise UnreadableError(f"Dockerfile'da özetle sabit tek FROM satırı bekleniyordu: {found}")
    return found[0]


def created_on(inspected: str) -> dt.date:
    """`{{json .Image}}` çıktısı (mimari → imaj ayarı): en eski mimarinin UTC günü."""
    try:
        return min(dt.datetime.fromisoformat(image["created"]).astimezone(dt.UTC).date()
                   for image in json.loads(inspected).values())
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise UnreadableError(f"imaj tarihi okunamadı ({exc!r})") from exc


def verdict(created: dt.date, today: dt.date) -> tuple[bool, str]:
    age = (today - created).days
    if age < 0:
        raise UnreadableError(f"imaj tarihi gelecekte ({created})")
    line = f"tarayıcı tabanı {created} tarihli, {age} günlük (sınır {MAX_AGE_DAYS})"
    if age <= MAX_AGE_DAYS:
        return True, f"tamam  {line}"
    return False, f"SAPMA  {line}; en az iki haftalık yeni Playwright MCP tabanı için plan açılmalı (ADR-078 ek 2)"


def inspect(image: str) -> str:
    cmd = ["docker", "buildx", "imagetools", "inspect", image, "--format", "{{json .Image}}"]
    try:
        return subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=INSPECT_TIMEOUT_S).stdout
    except subprocess.CalledProcessError as exc:
        raise UnreadableError(f"{image}: {exc.stderr.strip()}") from exc
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise UnreadableError(f"{image}: {exc}") from exc


def main() -> int:
    try:
        created = created_on(inspect(base_image(DOCKERFILE.read_text(encoding="utf-8"))))
        ok, line = verdict(created, dt.datetime.now(dt.UTC).date())
    except UnreadableError as exc:
        print(f"SAPMA  tarayıcı tabanının yaşı bilinmiyor: {exc}")
        return 1
    print(line)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
