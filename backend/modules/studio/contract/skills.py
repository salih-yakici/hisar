"""Skill (ADR-045; Agent Skills biçimi): platform ve kurum skill'leri, yayın anlık görüntüsü, seçim."""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Any, TypeGuard

from hisar_core.digest import canonical_digest
from hisar_core.errors import AppError
from hisar_core.frontmatter import split_front_matter
from hisar_core.json_values import is_object

# --- Skill (ADR-045; Agent Skills biçimi) ----------------------------------------------------------------------


class SkillKind(StrEnum):
    FORMAT = "format"       # biçim: yönerge talimata eklenir
    TASK = "task"           # görev: dizinde, gövde `read_skill` ile

    @classmethod
    def _missing_(cls, value: object) -> SkillKind | None:
        """Göç 0077 öncesi yayınlanmış sürümlerdeki eski değerler (`bicim`, `gorev`; tetikleyici sürümü değiştirmez)."""
        return {"bicim": cls.FORMAT, "gorev": cls.TASK}.get(str(value))


KINDS = tuple(SkillKind)
# Alt görevin araç grupları (AM3): kurumlar arası taşınabilsin diye araç adı değil sabit söz dağarcığı
TOOL_SCOPES = ("documents", "code", "browser", "browser_write", "connections", "connections_write")
# Agent Skills kuralları (agentskills.io): ad ≤ 64, küçük harf + rakam + tire; açıklama ≤ 1024
NAME_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$")
SKILL_DESCRIPTION_MAX = 1024
TITLE_MAX = 80
CATEGORY_MAX = 40
FORMAT_BODY_MAX = 1500             # biçim skill'i her turda talimata girer: kısa kalır
PLATFORM_BODY_MAX = 20_000
FILE_EXTENSIONS = (".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".xml", ".html", ".sql",
                   ".py", ".sh", ".js", ".ts")
SCRIPT_EXTENSIONS = (".py", ".sh", ".js", ".ts")   # H5'e (sandbox) kadar çalıştırılmaz
FILE_PATH = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}(?:/[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}){0,2}$")


@dataclass(frozen=True)
class Skill:
    """Çalıştırılabilir skill (platform ya da kurumun yayınlanmış sürümü). `instruction` = SKILL.md gövdesi."""

    slug: str
    name: str                      # görünen ad (title)
    category: str
    description: str               # modelin ne zaman yükleyeceğine karar verdiği metin
    instruction: str
    kind: SkillKind = SkillKind.FORMAT
    version: int = 1
    files: tuple[tuple[str, str], ...] = ()     # (yol, metin) — references/, templates/, examples/
    allowed_tools: tuple[str, ...] = ()         # bilgi amaçlı: skill araç VERMEZ (docs/19 §3.2)
    source: str = "platform"                    # platform | org
    tool_scope: tuple[str, ...] = ()            # alt görevin araç grupları (AM3); yalnızca daraltır

    @property
    def scripts(self) -> tuple[str, ...]:
        return tuple(p for p, _ in self.files if p.endswith(SCRIPT_EXTENSIONS))

    def file(self, path: str) -> str | None:
        return next((text for p, text in self.files if p == path), None)

    def snapshot(self) -> dict[str, Any]:
        """Asistan sürümüne kopyalanan tam içerik (ADR-043/045): sonradan değişse de yayın değişmez."""
        return {"source": self.source, "version": self.version, "kind": self.kind, "name": self.name,
                "category": self.category, "description": self.description, "body": self.instruction,
                "files": dict(self.files), "allowed_tools": list(self.allowed_tools),
                # boşken sözlükte yok: eski skill'lerin parmak izi değişmesin
                **({"tool_scope": list(self.tool_scope)} if self.tool_scope else {})}

    def content_hash(self) -> str:
        payload = {k: v for k, v in self.snapshot().items() if k not in ("source", "version")}
        return canonical_digest(payload)


def _is_mapping(value: object) -> TypeGuard[Mapping[str, Any]]:
    """Yayın anlık görüntüsü JSON kaydı: anahtar metin, değer dış veri (`isinstance` öğe türünü bilinmez bırakır)."""
    return isinstance(value, Mapping)


def from_snapshot(slug: str, entry: object) -> Skill | None:
    """Asistan sürümündeki kayıt → Skill. H3 biçimi (slug → yönerge metni) biçim skill'i sayılır (göç yok)."""
    if isinstance(entry, str):
        return Skill(slug, slug, "", "", entry)
    if not _is_mapping(entry):
        return None
    files: object = entry.get("files") or {}
    return Skill(slug, str(entry.get("name") or slug), str(entry.get("category") or ""),
                 str(entry.get("description") or ""), str(entry.get("body") or ""),
                 kind=SkillKind(str(entry.get("kind") or SkillKind.FORMAT)), version=int(entry.get("version") or 1),
                 files=tuple(sorted((str(p), str(t)) for p, t in files.items())) if _is_mapping(files) else (),
                 allowed_tools=tuple(map(str, entry.get("allowed_tools") or ())),
                 source=str(entry.get("source") or "platform"),
                 tool_scope=tuple(map(str, entry.get("tool_scope") or ())))


def check_tool_scope(scope: tuple[str, ...]) -> None:
    unknown = [s for s in scope if s not in TOOL_SCOPES]
    if unknown:
        raise AppError("validation_error", 422, f"Bilinmeyen araç kapsamı: {', '.join(unknown)}")


def _clean(text: object) -> str:
    return unicodedata.normalize("NFC", str(text or "")).replace("\r\n", "\n").strip()


def body_max_for(kind: str, body_max: int) -> int:
    """Skill gövdesinin etkin sınırı: biçim skill'i her turda talimata girer, kurumun sınırı FORMAT_BODY_MAX'ı aşamaz
    (ürün sabiti). Sunucu denetimi ve `/tenants/me` türetilmiş alanı aynı kuralı buradan okur."""
    return min(body_max, FORMAT_BODY_MAX) if kind == SkillKind.FORMAT else body_max


def check_fields(slug: str, title: str, kind: str, category: str, description: str, body: str,
                 body_max: int) -> None:
    """Ortak alan kuralları; ihlal → AppError(validation_error). Portal (kurum skill'i) ve katalog kullanır."""
    if not NAME_PATTERN.match(slug):
        raise AppError("validation_error", 422, "Kısa ad küçük harf, rakam ve tireden oluşmalı (en çok 64)")
    if kind not in KINDS:
        raise AppError("validation_error", 422, f"Tür: {', '.join(KINDS)}")
    if not 1 <= len(title) <= TITLE_MAX:
        raise AppError("validation_error", 422, f"Ad 1–{TITLE_MAX} karakter olmalı")
    if len(category) > CATEGORY_MAX:
        raise AppError("validation_error", 422, f"Kategori en çok {CATEGORY_MAX} karakter")
    if not 1 <= len(description) <= SKILL_DESCRIPTION_MAX:
        raise AppError("validation_error", 422, f"Açıklama 1–{SKILL_DESCRIPTION_MAX} karakter olmalı")
    limit = body_max_for(kind, body_max)
    if not 1 <= len(body) <= limit:
        raise AppError("validation_error", 422, f"Yönerge 1–{limit} karakter olmalı")


def check_files(files: Mapping[str, str], max_files: int, max_bytes: int, kind: str) -> tuple[tuple[str, str], ...]:
    """Ek dosyalar: yalnızca metin, düz yol (`..` yok, en çok 3 düzey), sayı ve toplam boyut sınırı."""
    if files and kind == SkillKind.FORMAT:
        raise AppError("validation_error", 422, "Biçim skill'inde ek dosya olmaz")
    if len(files) > max_files:
        raise AppError("skill_too_large", 413, f"En çok {max_files} ek dosya")
    out: list[tuple[str, str]] = []
    for raw_path, raw_text in files.items():
        path = str(raw_path).strip()
        if not FILE_PATH.match(path) or ".." in PurePosixPath(path).parts or path.upper() == "SKILL.MD":
            raise AppError("validation_error", 422, f"Geçersiz dosya yolu: {path[:80]}")
        if not path.lower().endswith(FILE_EXTENSIONS):
            raise AppError("validation_error", 422, f"Yalnızca metin dosyası: {path[:80]}")
        text = unicodedata.normalize("NFC", str(raw_text or "")).replace("\r\n", "\n")
        if "\x00" in text:
            raise AppError("validation_error", 422, f"İkili içerik kabul edilmez: {path[:80]}")
        out.append((path, text))
    if sum(len(t.encode()) for _, t in out) > max_bytes:
        raise AppError("skill_too_large", 413, f"Ek dosyaların toplamı en çok {max_bytes // 1024} KB")
    return tuple(sorted(out))


def skill_from_md(slug: str, text: str, files: Mapping[str, str] | None = None, source: str = "platform",
                  body_max: int = PLATFORM_BODY_MAX, max_files: int = 20, max_bytes: int = 256 * 1024) -> Skill:
    front, body = split_front_matter(text, "SKILL.md")
    name = str(front.get("name", ""))
    if name != slug:
        raise ValueError(f"SKILL.md: name ({name!r}) klasör adıyla aynı olmalı")
    meta: object = front.get("metadata") or {}
    if not is_object(meta):
        raise ValueError("SKILL.md: metadata bir eşleme olmalı")
    kind = str(meta.get("kind", "task"))
    title, category = _clean(meta.get("title") or slug), _clean(meta.get("category") or "")
    description = _clean(front.get("description"))
    raw_tools = front.get("allowed-tools") or front.get("allowed_tools") or ()
    tools = tuple(raw_tools.split() if isinstance(raw_tools, str) else map(str, raw_tools))
    raw_scope = front.get("tool-scope") or ()
    tool_scope = tuple(raw_scope.split() if isinstance(raw_scope, str) else map(str, raw_scope))
    try:
        version = int(str(meta.get("version", "1")))
        check_fields(slug, title, kind, category, description, body, body_max)
        checked = check_files(files or {}, max_files, max_bytes, kind)
        check_tool_scope(tool_scope)
    except (AppError, ValueError) as exc:
        raise ValueError(f"SKILL.md ({slug}): {getattr(exc, 'message', exc)}") from None
    return Skill(slug, title, category, description, body, kind=SkillKind(kind), version=version, files=checked,
                 allowed_tools=tools, source=source, tool_scope=tool_scope)


@dataclass(frozen=True)
class SkillIndex:
    """Bir asistana seçili skill'ler, türüne göre ayrılmış (talimat bileşimi ve `read_skill` için)."""

    formats: tuple[Skill, ...] = ()
    tasks: tuple[Skill, ...] = ()
    missing: tuple[str, ...] = field(default=())

    def task(self, slug: str) -> Skill | None:
        return next((s for s in self.tasks if s.slug == slug), None)


def select(selected: tuple[str, ...], available: Mapping[str, Skill],
           snapshot: Mapping[str, object] | None = None) -> SkillIndex:
    """Seçili slug'lar → skill'ler. Yayın sürümü kendi anlık görüntüsünden (ADR-043), taslak canlı depodan."""
    found: list[Skill] = []
    missing: list[str] = []
    for slug in selected:
        skill = from_snapshot(slug, snapshot[slug]) if snapshot is not None and slug in snapshot else (
            None if snapshot is not None else available.get(slug))
        if skill is None:
            missing.append(slug)
        else:
            found.append(skill)
    return SkillIndex(tuple(s for s in found if s.kind == SkillKind.FORMAT),
                      tuple(s for s in found if s.kind == SkillKind.TASK),
                      tuple(missing))


