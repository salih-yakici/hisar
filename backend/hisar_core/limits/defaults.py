"""Platform varsayılanlarını yükler ve katalogla birebir doğrular (fail-fast)."""
import tomllib
from collections.abc import Mapping
from pathlib import Path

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
        for name, value in (raw.get(section.value) or {}).items():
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
