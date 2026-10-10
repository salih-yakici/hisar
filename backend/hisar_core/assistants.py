"""Asistan tanımı ve katalog şablonu (docs/03 › Asistan tanımı şeması, docs/07).

portal-api doğrular ve saklar; agent-service çalıştırır — şema tek yerde.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import UUID

import yaml

from hisar_core.errors import AppError

BUILTIN_TOOLS = ("search_documents", "list_documents", "get_document", "calculate")
MODELS = ("strong", "medium")                    # takma ad (kural 3)
OUTPUT_FORMATS = ("markdown", "text")
SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$")
PROMPT_MAX = 8000
NAME_MAX = 80
DESCRIPTION_MAX = 500
MAX_TOOL_CALLS = 8
MAX_SKILLS = 6
# Kiracı asistanına verilemez: yerleşik asistan ve kaydedilmemiş taslak (docs/03)
RESERVED_SLUGS = frozenset({"dokuman-asistani", "genel-asistan", "taslak"})
DRAFT_SLUG = "taslak"


MAX_MCP = 5
MCP_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{1,30}[a-z0-9]")


@dataclass(frozen=True)
class Definition:
    model: str
    system_prompt: str
    tools: tuple[str, ...]
    temperature: float = 0.2
    output_format: str = "markdown"
    max_tool_calls: int = MAX_TOOL_CALLS
    skills: tuple[str, ...] = ()          # catalog/skills/*.yaml — talimata eklenen hazır yönerge paketleri
    mcp: tuple[str, ...] = ()             # kiracının onaylı MCP bağlantılarının kısa adları (ADR-021)
    stream: bool = True                   # cevap yazıldıkça akar (platform CHAT_STREAMING kapalıysa etkisiz)
    # Onaylı yazma (ADR-040): bağlantıların yazma araçları portal sohbetinde, kullanıcı onayıyla çalışır
    mcp_write: bool = False

    def to_dict(self) -> dict:
        return {**asdict(self), "tools": list(self.tools), "skills": list(self.skills), "mcp": list(self.mcp)}

    @classmethod
    def from_dict(cls, d: dict) -> Definition:
        return cls(model=str(d.get("model", "strong")), system_prompt=str(d.get("system_prompt", "")),
                   tools=tuple(d.get("tools") or ()), temperature=float(d.get("temperature", 0.2)),
                   output_format=str(d.get("output_format", "markdown")),
                   max_tool_calls=int(d.get("max_tool_calls", MAX_TOOL_CALLS)),
                   skills=tuple(d.get("skills") or ()), mcp=tuple(d.get("mcp") or ()),
                   stream=bool(d.get("stream", True)), mcp_write=bool(d.get("mcp_write", False)))

    def validated(self, max_tools: int, known_skills: frozenset[str] | set[str] | None = None,
                  known_mcp: frozenset[str] | set[str] | None = None) -> Definition:
        """Kullanıcı girdisi → temiz tanım; kural dışı → AppError(validation_error / tool_limit_reached)."""
        prompt = unicodedata.normalize("NFC", self.system_prompt).strip()
        if not prompt or len(prompt) > PROMPT_MAX:
            raise AppError("validation_error", 422, f"Sistem promptu 1–{PROMPT_MAX} karakter olmalı")
        if self.model not in MODELS:
            raise AppError("validation_error", 422, f"Model: {', '.join(MODELS)}")
        if self.output_format not in OUTPUT_FORMATS:
            raise AppError("validation_error", 422, f"Çıktı biçimi: {', '.join(OUTPUT_FORMATS)}")
        tools = tuple(dict.fromkeys(self.tools))
        unknown = [t for t in tools if t not in BUILTIN_TOOLS]
        if unknown:
            raise AppError("validation_error", 422, f"Bilinmeyen araç: {', '.join(unknown)}")
        if len(tools) > max_tools:
            raise AppError("tool_limit_reached", 409, f"Asistan başına en fazla {max_tools} araç")
        if not 0 <= self.temperature <= 1:
            raise AppError("validation_error", 422, "Sıcaklık 0–1 arası olmalı")
        if not 1 <= self.max_tool_calls <= MAX_TOOL_CALLS:
            raise AppError("validation_error", 422, f"Araç turu 1–{MAX_TOOL_CALLS} arası olmalı")
        skills = tuple(dict.fromkeys(self.skills))
        if len(skills) > MAX_SKILLS:
            raise AppError("validation_error", 422, f"En fazla {MAX_SKILLS} skill")
        if known_skills is not None and (unknown_skills := [k for k in skills if k not in known_skills]):
            raise AppError("validation_error", 422, f"Bilinmeyen skill: {', '.join(unknown_skills)}")
        mcp = tuple(dict.fromkeys(self.mcp))
        if len(mcp) > MAX_MCP or not all(MCP_SLUG.fullmatch(m) for m in mcp):
            raise AppError("validation_error", 422, f"En fazla {MAX_MCP} MCP bağlantısı")
        if known_mcp is not None and (unknown_mcp := [m for m in mcp if m not in known_mcp]):
            raise AppError("validation_error", 422, f"Onaylı olmayan MCP bağlantısı: {', '.join(unknown_mcp)}")
        return Definition(self.model, prompt, tools, round(self.temperature, 2), self.output_format,
                          self.max_tool_calls, skills, mcp, bool(self.stream), bool(self.mcp_write) and bool(mcp))


@dataclass(frozen=True)
class Skill:
    """Hazır yönerge paketi (1.10.4): asistanın talimatına eklenir; araç değildir, kod çalıştırmaz."""

    slug: str
    name: str
    category: str
    description: str
    instruction: str


def load_skills(directory: Path) -> dict[str, Skill]:
    skills: dict[str, Skill] = {}
    for path in sorted(directory.glob("*.yaml")) if directory.is_dir() else []:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        slug = str(raw.get("slug", ""))
        if not SLUG_PATTERN.match(slug) or path.stem != slug:
            raise RuntimeError(f"skills/{path.name}: slug dosya adıyla aynı ve biçime uygun olmalı")
        fields = {k: str(raw.get(k, "")).strip() for k in ("name", "category", "description", "instruction")}
        if not all(fields.values()) or len(fields["instruction"]) > 1500:
            raise RuntimeError(f"skills/{path.name}: name, category, description, instruction zorunlu (≤ 1500)")
        skills[slug] = Skill(slug, **fields)
    return skills


def fingerprint(definition: Definition, collection_ids: Iterable[UUID | str]) -> str:
    """Asistanın çalışan içeriğinin parmak izi (ADR-043): tanım + koleksiyonlar. Taslak yayınla aynı mı, son
    değerlendirme bu taslakla mı koştu — ikisi bununla karşılaştırılır."""
    payload = {"definition": definition.to_dict(), "collections": sorted(str(c) for c in collection_ids)}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def compose_system_prompt(definition: Definition, skills: dict[str, Skill],
                          snapshot: dict[str, str] | None = None) -> str:
    """Asistan talimatı + seçili skill yönergeleri. Yayın sürümü skill metnini kendi anlık görüntüsünden alır
    (`snapshot`, ADR-043: katalog sonra değişse de yayın değişmez); yoksa canlı katalog. Bilinmeyen skill atlanır."""
    if snapshot is not None:
        extra = [snapshot[s] for s in definition.skills if s in snapshot]
    else:
        extra = [skills[s].instruction for s in definition.skills if s in skills]
    if not extra:
        return definition.system_prompt
    return definition.system_prompt + "\n\nEk yönergeler:\n" + "\n".join(f"- {e.strip()}" for e in extra)


@dataclass(frozen=True)
class Evaluation:
    """Son değerlendirme özeti (evals/reports/<tarih>-<slug>.md). Rozet buna dayanır (docs/07)."""

    passed: int
    total: int
    date: str
    report: str


@dataclass(frozen=True)
class Template:
    slug: str
    version: int
    name: str
    description: str
    definition: Definition
    document_types: tuple[str, ...] = ()
    example_questions: tuple[str, ...] = ()
    verified: bool = False
    evaluation: Evaluation | None = None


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
        )
    return templates
