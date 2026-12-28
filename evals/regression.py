"""Gerileme karşılaştırması (WA adım 5; saf): web araması olmayan senaryolarda yeni koşu tabanla, aynı tekrar sayısı
`r` ile, senaryo başına geçti / kaldı olarak karşılaştırılır (tasarım kaydı ai-quality notu).

Her koşu raporun yanına öğe sonuçlarını yazar (`<rapor>.json`): öğe kimliği → tekrar başına geçti (True), kaldı
(False) ya da ölçülemedi (None: yargıç okunamadı). Senaryo, ölçülen tekrarlarının yarısından fazlasında geçtiyse geçti
sayılır; gerileme = tabanda geçen, yeni koşuda kalan web'siz öğe. Tekrar sayısı ya da koşu başına araç hakkı
(`CALLS`) farklıysa karşılaştırma yapılmaz.
"""
from __future__ import annotations

import json
from pathlib import Path

CALLS = "tool_calls"           # koşunun etkin araç hakkı (`agent_tool_calls_per_run`)
UNSTATED_CALLS = 15            # alan yazılmadan önceki dosyalar: ürün değeri o gün 15'ti (AHD adım 1)


def passed(results: list[bool | None]) -> bool | None:
    """Senaryo kararı: ölçülen tekrarların çoğunluğu; hiç ölçülmediyse None."""
    measured = [r for r in results if r is not None]
    return sum(measured) * 2 > len(measured) if measured else None


def write(path: Path, repeats: int, items: dict[str, dict], *, calls: int, rule: int | None = None) -> None:
    """`items`: kimlik → {"web": bool, "ok": [tekrar sonuçları]}. `calls`: koşunun etkin araç hakkı
    (`tool_calls.effective`); her dosyaya yazılır. `rule`: puanlama kuralının sürümü (varsa)."""
    data = {"r": repeats, **({} if rule is None else {"rule": rule}), CALLS: calls, "items": items}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data.get("r"), int) or not isinstance(data.get("items"), dict):
        raise ValueError(f"taban dosyası biçimi tanınmadı: {path}")
    return data


def calls_of(data: dict) -> int:
    """Koşunun etkin araç hakkı; alanı taşımayan eski dosyada `UNSTATED_CALLS`."""
    return data.get(CALLS, UNSTATED_CALLS)


def without(base: dict, current: dict, keys: set[str]) -> tuple[dict, dict, list[str]]:
    """Kuralı değişen öğeler iki tarafta da kıyastan çıkar (eksik ya da ölçülemeyen sayılmaz); dönüşün sonu tabandan
    çıkanlardır."""
    def rest(data: dict) -> dict:
        return {**data, "items": {k: v for k, v in data["items"].items() if k not in keys}}
    return rest(base), rest(current), sorted(keys & base["items"].keys())


def compare(base: dict, current: dict) -> dict:
    """Web'siz öğelerde gerileme. Dönüş: aynı `r` ve aynı araç hakkı mı, karşılaştırılan, gerileyen,
    ölçülemeyen (iki taraftan birinde karar yok), tabanda olup yeni koşuda olmayan öğeler."""
    head = {"same_r": base["r"] == current["r"], "base_r": base["r"], "r": current["r"],
            "same_calls": calls_of(base) == calls_of(current), "base_calls": calls_of(base), "calls": calls_of(current)}
    if not (head["same_r"] and head["same_calls"]):
        return {**head, "compared": 0, "regressed": [], "unmeasured": [], "missing": []}
    own = {k: v for k, v in current["items"].items() if not v["web"]}
    regressed, unmeasured, compared = [], [], 0
    for key, item in sorted(own.items()):
        if key not in base["items"]:
            continue
        before, after = passed(base["items"][key]["ok"]), passed(item["ok"])
        if before is None or after is None:
            unmeasured.append(key)
            continue
        compared += 1
        if before and not after:
            regressed.append(key)
    missing = sorted(k for k, v in base["items"].items() if not v["web"] and k not in own)
    return {**head, "compared": compared, "regressed": regressed, "unmeasured": unmeasured, "missing": missing}


def verdict(result: dict | None, limit: int) -> tuple[str, bool | None, str]:
    """Kabul satırı. Taban yoksa ölçülemedi; `r` ya da araç hakkı farklıysa, öğe ölçülemediyse ya da tabandaki
    öğe eksikse KALDI (karşılaştırma eksik kanıta dayanır)."""
    label = f"web kapalı senaryolarda gerileme ≤ {limit} (aynı r, senaryo başına)"
    if result is None:
        return label, None, "taban verilmedi (--baseline)"
    if not result["same_r"]:
        return label, False, f"r farklı: taban {result['base_r']}, koşu {result['r']}"
    if not result["same_calls"]:
        return label, False, f"araç hakkı farklı: taban {result['base_calls']}, koşu {result['calls']}"
    value = f"{len(result['regressed'])}/{result['compared']} (r={result['r']})"
    if result["unmeasured"] or result["missing"]:
        value += f"; ölçülemeyen {len(result['unmeasured'])}, eksik {len(result['missing'])}"
    ok = len(result["regressed"]) <= limit and not result["missing"] and not result["unmeasured"]
    return label, ok, value


def lines(result: dict | None) -> list[str]:
    """Rapor bölümü: gerileyen, ölçülemeyen ve eksik öğeler."""
    if result is None or not (result["same_r"] and result["same_calls"]):
        return []
    out = ["", "## Gerileme (web kapalı senaryolar, tabana göre)", ""]
    for title, keys in (("Gerileyen", result["regressed"]), ("Ölçülemeyen", result["unmeasured"]),
                        ("Tabanda olup koşmayan", result["missing"])):
        out.append(f"- {title}: {', '.join(keys) if keys else 'yok'}")
    return out
