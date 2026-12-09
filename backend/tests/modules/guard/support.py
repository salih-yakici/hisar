"""guard birim testlerinin ortak yardımcıları: KVKK paketi ve göç 0115'in `tenant_guardrails` → profil eşlemesi."""
from __future__ import annotations

from pathlib import Path

from modules.guard.adapters.pack import load_pack
from modules.guard.contract import Category

PACK = load_pack(Path(__file__).resolve().parents[4] / "catalog" / "guardrails" / "kvkk.yaml")


def migrated_policy(settings: dict) -> dict:
    """Göç 0115'in SQL eşlemesinin aynısı (veri göçü testi `tests/db/test_guard_tables.py` SQL'in kendisini sınar)."""
    off = {c.value: "off" for c in Category}
    return {"mode": "enforce" if settings.get("enabled") else "monitor", "refusal": None, "rules": {
        "input": dict(off), "output": dict(off),
        "entities": {k: {"enabled": bool(v.get("enabled")), "action": v["action"].lower()}
                     for k, v in (settings.get("entities") or {}).items()},
        "custom": [{**c, "action": c["action"].lower()} for c in settings.get("custom") or []],
        "topics": [], "scan_output": bool(settings.get("scan_output")),
        "scan_documents": settings.get("scan_documents", True)}}
