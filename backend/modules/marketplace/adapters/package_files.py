"""Depodaki ajan paketini okur (MP adım 2): `catalog/marketplace/<paket>/`.

    package.yaml     kart, yayıncı, görünürlük, tür, sürüm, yapılandırma şeması, tanım (talimat hariç)
    instructions.md  talimat (mühürlenir)
    skills/<ad>/     paketin kendi skill'leri (SKILL.md + ek dosyalar; mühürlenir)
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from modules.marketplace.adapters.mustache_tags import mustache_tags
from modules.marketplace.domain.package import PackageSource, build_package


def load_package(folder: Path, platform_skills: frozenset[str]) -> PackageSource:
    meta_file = folder / "package.yaml"
    if not meta_file.is_file():
        raise AppError("validation_error", 422, f"Paket: {folder.name}/package.yaml yok")
    meta = yaml.safe_load(meta_file.read_text(encoding="utf-8"))
    if not is_object(meta):
        raise AppError("validation_error", 422, "Paket: package.yaml nesne olmalı")
    md = folder / "instructions.md"
    instructions = md.read_text(encoding="utf-8") if md.is_file() else None
    return build_package(folder.name, meta, instructions, _skills(folder / "skills"), platform_skills,
                         mustache_tags)


def _skills(folder: Path) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for skill in sorted(p for p in folder.iterdir() if p.is_dir()) if folder.is_dir() else []:
        md = skill / "SKILL.md"
        if not md.is_file():
            raise AppError("validation_error", 422, f"Paket: skills/{skill.name}/SKILL.md yok")
        out[skill.name] = {"md": md.read_text(encoding="utf-8"),
                           "files": {str(f.relative_to(skill)): f.read_text(encoding="utf-8")
                                     for f in sorted(skill.rglob("*")) if f.is_file() and f.name != "SKILL.md"}}
    return out
