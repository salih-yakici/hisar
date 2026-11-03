"""Bağlı sistem araçlarının okunur adları (catalog/mcp/catalog.yaml › `labels`): adım ve onay kartı.

Katalog verisi kendi çevirisini taşır (ADR-023 eki): Türkçe zorunlu, İngilizce isteğe bağlı (ön yüz yoksa Türkçeyi
gösterir). Dosya düzeyi `labels` her sisteme ortak alan adları, katlanacak teknik alanlar ve tarayıcı araçları
(`browser` kartı olarak); kart düzeyi `labels` o sistemin araç ve alan adları. Bozuk etiket atlanır, servis açılır.
"""
from __future__ import annotations

import re

NAME = re.compile(r"[A-Za-z0-9_.-]{1,80}")
LANGS = ("tr", "en")
TEXT_MAX = 120
BROWSER = "browser"


def _text(raw: object, issues: list[str], where: str) -> dict[str, str] | None:
    if not isinstance(raw, dict) or not isinstance(raw.get("tr"), str) or not raw["tr"].strip():
        issues.append(f"{where}: tr gerekli")
        return None
    out = {}
    for lang in LANGS:
        value = raw.get(lang)
        if value is None:
            continue
        if not isinstance(value, str) or not value.strip() or len(value) > TEXT_MAX:
            issues.append(f"{where}.{lang}: 1–{TEXT_MAX} karakter metin")
            return None
        out[lang] = " ".join(value.split())
    return out


def _tools(raw: object, issues: list[str], where: str) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for name, spec in (raw or {}).items() if isinstance(raw, dict) else ():
        at = f"{where}.tools.{name}"
        if not isinstance(name, str) or not NAME.fullmatch(name) or not isinstance(spec, dict):
            issues.append(f"{at}: geçersiz araç")
            continue
        done, act = _text(spec.get("done"), issues, f"{at}.done"), _text(spec.get("act"), issues, f"{at}.act")
        arg = spec.get("arg")
        if arg is not None and (not isinstance(arg, str) or not NAME.fullmatch(arg)):
            issues.append(f"{at}.arg: alan adı")
            continue
        if done is None or act is None:
            continue
        if arg is None and any("{{value}}" in t for t in (*done.values(), *act.values())):
            issues.append(f"{at}: {{{{value}}}} için arg gerekli")
            continue
        out[name] = {"done": done, "act": act, **({"arg": arg} if arg else {})}
    return out


def _fields(raw: object, issues: list[str], where: str) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for name, spec in (raw or {}).items() if isinstance(raw, dict) else ():
        if not isinstance(name, str) or not NAME.fullmatch(name):
            issues.append(f"{where}.fields.{name}: geçersiz alan")
            continue
        if (text := _text(spec, issues, f"{where}.fields.{name}")) is not None:
            out[name] = text
    return out


def parse_tool_labels(catalog: dict) -> tuple[dict, list[str]]:
    """Katalog → ({fields, technical, cards: {slug: {tools, fields}}}, sorunlar). Kartı olmayan sistemde ön yüz
    sunucunun başlığına, o da yoksa ham ada düşer."""
    issues: list[str] = []
    common = catalog.get("labels") if isinstance(catalog.get("labels"), dict) else {}
    technical = [t for t in common.get("technical") or () if isinstance(t, str) and NAME.fullmatch(t)]
    cards: dict[str, dict] = {}
    if isinstance(common.get(BROWSER), dict):
        cards[BROWSER] = {"tools": _tools(common[BROWSER].get("tools"), issues, f"labels.{BROWSER}"), "fields": {}}
    for card in catalog.get("servers") or ():
        labels = card.get("labels") if isinstance(card, dict) else None
        if not isinstance(labels, dict):
            continue
        slug = str(card["slug"])
        tools, fields = _tools(labels.get("tools"), issues, slug), _fields(labels.get("fields"), issues, slug)
        if tools or fields:
            cards[slug] = {"tools": tools, "fields": fields}
    return {"fields": _fields(common.get("fields"), issues, "labels"), "technical": technical, "cards": cards}, issues
