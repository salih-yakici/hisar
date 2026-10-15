"""Katalog dosyaları (catalog/*.yaml şablonlar, catalog/skills/<ad>/SKILL.md platform skill'leri) → studio tipleri.
Hatalı şablon ya da skill servisi başlatmaz (kısıt dosyasıyla aynı ilke)."""
from __future__ import annotations

from pathlib import Path

import yaml

from hisar_core.errors import AppError
from modules.studio.contract import SLUG_PATTERN, Definition, Evaluation, Skill, Template, skill_from_md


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
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        slug = str(raw.get("slug", ""))
        if not SLUG_PATTERN.match(slug) or path.stem != slug:
            raise RuntimeError(f"{path.name}: slug dosya adıyla aynı ve biçime uygun olmalı")
        if slug in templates:
            raise RuntimeError(f"{path.name}: yinelenen slug")
        try:
            definition = Definition.from_dict(raw).validated(max_tools, known_skills)
        except AppError as exc:
            raise RuntimeError(f"{path.name}: {exc.message}") from None
        name, description = str(raw.get("name", "")).strip(), str(raw.get("description", "")).strip()
        if not name or not description:
            raise RuntimeError(f"{path.name}: name ve description zorunlu")
        evaluation = None
        if raw.get("evaluation"):
            e = raw["evaluation"]
            evaluation = Evaluation(int(e["passed"]), int(e["total"]), str(e["date"]), str(e["report"]))
        if raw.get("verified") and (evaluation is None or evaluation.total < 40):
            # docs/07: değerlendirme seti (en az 40 senaryo) olmadan şablon doğrulanmış sayılmaz
            raise RuntimeError(f"{path.name}: verified için en az 40 senaryoluk evaluation gerekli")
        templates[slug] = Template(
            slug=slug, version=int(raw.get("version", 1)), name=name, description=description,
            definition=definition, document_types=tuple(map(str, raw.get("document_types") or ())),
            example_questions=tuple(map(str, raw.get("example_questions") or ())),
            verified=bool(raw.get("verified", False)), evaluation=evaluation,
            category=str(raw.get("category") or "Genel").strip()[:40] or "Genel",
        )
    return templates
