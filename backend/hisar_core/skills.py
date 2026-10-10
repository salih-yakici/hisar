"""Skill deposu (ADR-045, docs/19 §3.2): Agent Skills biçimi — klasör + `SKILL.md` (+ ek metin dosyaları).

İki tür:
- `bicim`: kısa üslup yönergesi; seçilince asistanın talimatına her zaman eklenir.
- `gorev`: görev bilgisi (ör. JQL yazımı); talimatta yalnızca ad + açıklama, gövde ve ek dosyalar gerekince
  `skill_oku` aracıyla yüklenir (aşamalı açıklama).

Kaynak: platform (`catalog/skills/<slug>/`, sürümlü, repo) ya da kurum (portalda yazılır, tabloda, sürümlü).
Ayrıştırma ve doğrulama tek yerde; portal-api (yazma) ve agent-service (çalıştırma) bunu kullanır. IO yalnızca
`load_skills`'te (açılışta katalog).
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import yaml

from hisar_core.errors import AppError

KINDS = ("bicim", "gorev")
# Agent Skills kuralları (agentskills.io): ad ≤ 64, küçük harf + rakam + tire; açıklama ≤ 1024
NAME_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?$")
DESCRIPTION_MAX = 1024
TITLE_MAX = 80
CATEGORY_MAX = 40
FORMAT_BODY_MAX = 1500             # biçim skill'i her turda talimata girer: kısa kalır
PLATFORM_BODY_MAX = 20_000
FILE_EXTENSIONS = (".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".xml", ".html", ".sql",
                   ".py", ".sh", ".js", ".ts")
SCRIPT_EXTENSIONS = (".py", ".sh", ".js", ".ts")   # H5'e (sandbox) kadar çalıştırılmaz
FILE_PATH = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}(?:/[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}){0,2}$")
_FRONT = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.DOTALL)


@dataclass(frozen=True)
class Skill:
    """Çalıştırılabilir skill (platform ya da kurumun yayınlanmış sürümü). `instruction` = SKILL.md gövdesi."""

    slug: str
    name: str                      # görünen ad (title)
    category: str
    description: str               # modelin ne zaman yükleyeceğine karar verdiği metin
    instruction: str
    kind: str = "bicim"
    version: int = 1
    files: tuple[tuple[str, str], ...] = ()     # (yol, metin) — references/, templates/, examples/
    allowed_tools: tuple[str, ...] = ()         # bilgi amaçlı: skill araç VERMEZ (docs/19 §3.2)
    source: str = "platform"                    # platform | kurum

    @property
    def scripts(self) -> tuple[str, ...]:
        return tuple(p for p, _ in self.files if p.endswith(SCRIPT_EXTENSIONS))

    def file(self, path: str) -> str | None:
        return next((text for p, text in self.files if p == path), None)

    def snapshot(self) -> dict:
        """Asistan sürümüne kopyalanan tam içerik (ADR-043/045): sonradan değişse de yayın değişmez."""
        return {"source": self.source, "version": self.version, "kind": self.kind, "name": self.name,
                "category": self.category, "description": self.description, "body": self.instruction,
                "files": dict(self.files), "allowed_tools": list(self.allowed_tools)}

    def content_hash(self) -> str:
        payload = {k: v for k, v in self.snapshot().items() if k not in ("source", "version")}
        return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def from_snapshot(slug: str, entry: object) -> Skill | None:
    """Asistan sürümündeki kayıt → Skill. H3 biçimi (slug → yönerge metni) biçim skill'i sayılır (göç yok)."""
    if isinstance(entry, str):
        return Skill(slug, slug, "", "", entry)
    if not isinstance(entry, Mapping):
        return None
    files = entry.get("files") or {}
    return Skill(slug, str(entry.get("name") or slug), str(entry.get("category") or ""),
                 str(entry.get("description") or ""), str(entry.get("body") or ""),
                 kind=str(entry.get("kind") or "bicim"), version=int(entry.get("version") or 1),
                 files=tuple(sorted((str(p), str(t)) for p, t in files.items())) if isinstance(files, Mapping) else (),
                 allowed_tools=tuple(map(str, entry.get("allowed_tools") or ())),
                 source=str(entry.get("source") or "platform"))


# --- doğrulama -------------------------------------------------------------------------------------------
def _clean(text: object) -> str:
    return unicodedata.normalize("NFC", str(text or "")).replace("\r\n", "\n").strip()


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
    if not 1 <= len(description) <= DESCRIPTION_MAX:
        raise AppError("validation_error", 422, f"Açıklama 1–{DESCRIPTION_MAX} karakter olmalı")
    limit = min(body_max, FORMAT_BODY_MAX) if kind == "bicim" else body_max
    if not 1 <= len(body) <= limit:
        raise AppError("validation_error", 422, f"Yönerge 1–{limit} karakter olmalı")


def check_files(files: Mapping[str, str], max_files: int, max_bytes: int, kind: str) -> tuple[tuple[str, str], ...]:
    """Ek dosyalar: yalnızca metin, düz yol (`..` yok, en çok 3 düzey), sayı ve toplam boyut sınırı."""
    if files and kind == "bicim":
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


# --- SKILL.md -----------------------------------------------------------------------------------------------
def parse_skill_md(text: str) -> tuple[dict, str]:
    """`---` ön bilgisi (YAML) + gövde. Ön bilgi yoksa ya da bozuksa ValueError."""
    match = _FRONT.match(text.replace("\r\n", "\n"))
    if not match:
        raise ValueError("SKILL.md: '---' ön bilgisi gerekli")
    try:
        front = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as exc:
        raise ValueError(f"SKILL.md: ön bilgi okunamadı ({exc.__class__.__name__})") from None
    if not isinstance(front, dict):
        raise ValueError("SKILL.md: ön bilgi bir eşleme olmalı")
    return front, text[match.end():].strip()


def render_skill_md(skill: Skill) -> str:
    """Kurum skill'inin dışa görünümü (Agent Skills biçimi): ön bilgi + gövde."""
    front: dict = {"name": skill.slug, "description": skill.description,
                   "metadata": {"title": skill.name, "kind": skill.kind, "category": skill.category,
                                "version": str(skill.version)}}
    if skill.allowed_tools:
        front["allowed-tools"] = " ".join(skill.allowed_tools)
    return "---\n" + yaml.safe_dump(front, allow_unicode=True, sort_keys=False) + "---\n\n" + skill.instruction + "\n"


def skill_from_md(slug: str, text: str, files: Mapping[str, str] | None = None, source: str = "platform",
                  body_max: int = PLATFORM_BODY_MAX, max_files: int = 20, max_bytes: int = 256 * 1024) -> Skill:
    front, body = parse_skill_md(text)
    name = str(front.get("name", ""))
    if name != slug:
        raise ValueError(f"SKILL.md: name ({name!r}) klasör adıyla aynı olmalı")
    meta = front.get("metadata") or {}
    if not isinstance(meta, dict):
        raise ValueError("SKILL.md: metadata bir eşleme olmalı")
    kind = str(meta.get("kind", "gorev"))
    title, category = _clean(meta.get("title") or slug), _clean(meta.get("category") or "")
    description = _clean(front.get("description"))
    raw_tools = front.get("allowed-tools") or front.get("allowed_tools") or ()
    tools = tuple(raw_tools.split() if isinstance(raw_tools, str) else map(str, raw_tools))
    try:
        version = int(str(meta.get("version", "1")))
        check_fields(slug, title, kind, category, description, body, body_max)
        checked = check_files(files or {}, max_files, max_bytes, kind)
    except (AppError, ValueError) as exc:
        raise ValueError(f"SKILL.md ({slug}): {getattr(exc, 'message', exc)}") from None
    return Skill(slug, title, category, description, body, kind=kind, version=version, files=checked,
                 allowed_tools=tools, source=source)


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


@dataclass(frozen=True)
class SkillIndex:
    """Bir asistana seçili skill'ler, türüne göre ayrılmış (talimat bileşimi ve `skill_oku` için)."""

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
    return SkillIndex(tuple(s for s in found if s.kind == "bicim"), tuple(s for s in found if s.kind == "gorev"),
                      tuple(missing))
