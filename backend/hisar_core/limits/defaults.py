"""Platform varsayılanlarını yükler ve katalogla birebir doğrular (fail-fast)."""
import re
import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from hisar_core.limits.catalog import BOUNDS, FLAGS, Limit, Scope, scope_of


class LimitsConfigError(RuntimeError):
    pass


def load_defaults(path: Path) -> Mapping[Limit, int]:
    try:
        raw = tomllib.loads(path.read_text())
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise LimitsConfigError(f"{path} okunamadı: {exc}") from exc

    values: dict[Limit, int] = {}
    seen: set[Limit] = set()
    problems: list[str] = []
    for section in Scope:
        entries: dict[str, Any] = raw.get(section.value) or {}
        for name, value in entries.items():
            try:
                limit = Limit(name)
            except ValueError:
                problems.append(f"bilinmeyen anahtar: [{section}] {name}")
                continue
            seen.add(limit)
            if scope_of(limit) is not section:
                problems.append(f"{name} [{scope_of(limit)}] bölümünde olmalı")
            elif not isinstance(value, int) or isinstance(value, bool) or value < 0:
                problems.append(f"{name} negatif olmayan tam sayı olmalı")
            elif limit in FLAGS and value not in (0, 1):
                problems.append(f"{name} bayraktır: 0 ya da 1")
            elif limit in BOUNDS and not BOUNDS[limit][0] <= value <= BOUNDS[limit][1]:
                problems.append(f"{name} {BOUNDS[limit][0]}–{BOUNDS[limit][1]} arası olmalı")
            else:
                values[limit] = value

    problems += [f"eksik anahtar: {m}" for m in sorted(set(Limit) - seen)]
    if problems:
        raise LimitsConfigError(f"{path}: " + "; ".join(problems))
    return values


# Yorumun başındaki iç etiket (ADR-087:, AM3:, OT O4:, KK-C:, security Y2: …) ve yalın ADR göndermesi: operatöre
# gösterilen ipucunda gereksiz
_TAG = re.compile(r"^(?:(?:ADR-\d+|security [A-Z]\d+|[A-Z]{1,3}(?:-[A-Z])?\d*(?: [A-Z]\d+)?)(?:, [^:]{1,24})?:\s*)+")
_REF = re.compile(r"\s*\((?:ADR-\d+(?:, ADR-\d+)*)\)")
_LINE = re.compile(r"^([a-z0-9_]+)\s*=\s*[^#]*#\s*(.+?)\s*$")


def load_hints(path: Path) -> dict[Limit, str]:
    """Kısıtın ne işe yaradığı (operatör konsolunda ipucu ve arama): limits.toml'daki satır yorumu, tek kaynak."""
    hints: dict[Limit, str] = {}
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return hints
    for line in lines:
        match = _LINE.match(line)
        if not match:
            continue
        try:
            limit = Limit(match.group(1))
        except ValueError:
            continue
        text = _REF.sub("", _TAG.sub("", match.group(2))).strip()
        if text:
            hints[limit] = text[0].upper() + text[1:]
    return hints

