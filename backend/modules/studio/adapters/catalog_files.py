"""Katalog dosyaları (catalog/*.yaml şablonlar, catalog/skills/<ad>/SKILL.md platform skill'leri) → studio tipleri.
Hatalı şablon ya da skill servisi başlatmaz (kısıt dosyasıyla aynı ilke)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from hisar_core.errors import AppError
from modules.studio.contract import Skill, Template, skill_from_md
from modules.studio.domain.template_rules import parse_template


def load_skills(directory: Path) -> dict[str, Skill]:
    """catalog/skills/<slug>/SKILL.md (+ ek dosyalar) → platform skill'leri. Hatalı skill servisi başlatmaz."""
    skills: dict[str, Skill] = {}
    for folder in sorted(p for p in directory.iterdir() if p.is_dir()) if directory.is_dir() else []:
        md = folder / "SKILL.md"
        if not md.is_file():
            raise RuntimeError(f"skills/{folder.name}: SKILL.md yok")
        files = {f.relative_to(folder).as_posix(): f.read_text(encoding="utf-8")
                 for f in sorted(folder.rglob("*")) if f.is_file() and f != md}
        try:
            skills[folder.name] = skill_from_md(folder.name, md.read_text(encoding="utf-8"), files)
        except ValueError as exc:
            raise RuntimeError(f"skills/{folder.name}: {exc}") from None
    return skills


def load_catalog(directory: Path, max_tools: int) -> dict[str, Template]:
    """catalog/*.yaml → şablonlar. Hatalı şablon servisi başlatmaz (kısıt dosyasıyla aynı ilke)."""
    known_skills = frozenset(load_skills(directory / "skills"))
    templates: dict[str, Template] = {}
    for path in sorted(directory.glob("*.yaml")):
        raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if str(raw.get("slug", "")) != path.stem:
            raise RuntimeError(f"{path.name}: slug dosya adıyla aynı ve biçime uygun olmalı")
        if path.stem in templates:
            raise RuntimeError(f"{path.name}: yinelenen slug")
        try:
            templates[path.stem] = parse_template(raw, max_tools=max_tools, known_skills=known_skills)
        except AppError as exc:
            raise RuntimeError(f"{path.name}: {exc.message}") from None
    return templates
