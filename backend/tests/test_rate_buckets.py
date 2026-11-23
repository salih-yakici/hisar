"""Hız sınırı kovaları (DZ4 adım 6, K4; `hisar_core/ratelimit.py`): kovalar sahibin sözleşmesinde ya da kendi
modülünde adlı `RateBucket` sabiti. Her kovanın kısıt (ya da ayar) adındaki pencere soneki kovanın penceresiyle eşleşir;
önek tireli tek biçimde ve tek tanımda."""
from __future__ import annotations

import ast
import importlib
import re
from pathlib import Path

from hisar_core.ratelimit import PER_DAY, PER_HOUR, PER_MINUTE, RateBucket

BACKEND = Path(__file__).resolve().parents[1]
WINDOWS = {"per_minute": PER_MINUTE, "per_hour": PER_HOUR, "per_day": PER_DAY}
PREFIX = re.compile(r"[a-z]+(-[a-z]+)*")


def _buckets() -> dict[str, RateBucket]:
    """`AD = RateBucket(...)` modül sabitleri: "modül.AD" → kova (modül içe alınarak)."""
    out: dict[str, RateBucket] = {}
    for root in ("hisar_core", "modules", "apps"):
        for f in sorted((BACKEND / root).rglob("*.py")):
            tree = ast.parse(f.read_text(encoding="utf-8"))
            names = [t.id for n in tree.body if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call)
                     and isinstance(n.value.func, ast.Name) and n.value.func.id == "RateBucket"
                     for t in n.targets if isinstance(t, ast.Name)]
            if names:
                module = importlib.import_module(".".join(f.relative_to(BACKEND).with_suffix("").parts))
                out.update({f"{module.__name__}.{n}": getattr(module, n) for n in names})
    return out


def test_buckets_exist_and_are_rate_buckets():
    buckets = _buckets()
    assert len(buckets) >= 12 and all(isinstance(b, RateBucket) for b in buckets.values())


def test_limit_suffix_matches_window():
    for where, bucket in _buckets().items():
        units = [unit for unit in WINDOWS if unit in bucket.limit]
        assert len(units) == 1, f"{where}: kısıt adı tek pencere soneki taşımalı ({bucket.limit})"
        assert WINDOWS[units[0]] == bucket.window_s, f"{where}: {bucket.limit} ≠ {bucket.window_s} sn"


def test_prefix_is_hyphenated_and_unique():
    buckets = _buckets()
    assert all(PREFIX.fullmatch(b.prefix) for b in buckets.values()), "önek küçük harf, tireli (key-create)"
    prefixes = [b.prefix for b in buckets.values()]
    assert len(prefixes) == len(set(prefixes)), "aynı önek iki kovada (sayaç paylaşılır)"


def test_key_joins_subjects():
    assert RateBucket("chat-file", PER_HOUR, "chat_attachments_per_hour").key("t", "u") == "chat-file:t:u"
