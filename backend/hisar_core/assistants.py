"""Asistan tanımı ve katalog şablonu (docs/03 › Asistan tanımı şeması, docs/07).

portal-api doğrular ve saklar; agent-service çalıştırır — şema tek yerde.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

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
# Kiracı asistanına verilemez: yerleşik asistan ve kaydedilmemiş taslak (docs/03)
RESERVED_SLUGS = frozenset({"dokuman-asistani", "taslak"})
DRAFT_SLUG = "taslak"


@dataclass(frozen=True)
class Definition:
    model: str
    system_prompt: str
    tools: tuple[str, ...]
    temperature: float = 0.2
    output_format: str = "markdown"
    max_tool_calls: int = MAX_TOOL_CALLS

    def to_dict(self) -> dict:
        return {**asdict(self), "tools": list(self.tools)}

    @classmethod
    def from_dict(cls, d: dict) -> Definition:
        return cls(model=str(d.get("model", "strong")), system_prompt=str(d.get("system_prompt", "")),
                   tools=tuple(d.get("tools") or ()), temperature=float(d.get("temperature", 0.2)),
                   output_format=str(d.get("output_format", "markdown")),
                   max_tool_calls=int(d.get("max_tool_calls", MAX_TOOL_CALLS)))

    def validated(self, max_tools: int) -> Definition:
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
        return Definition(self.model, prompt, tools, round(self.temperature, 2), self.output_format,
                          self.max_tool_calls)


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
    templates: dict[str, Template] = {}
    for path in sorted(directory.glob("*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        slug = str(raw.get("slug", ""))
        if not SLUG_PATTERN.match(slug) or path.stem != slug:
            raise RuntimeError(f"{path.name}: slug dosya adıyla aynı ve biçime uygun olmalı")
        if slug in templates:
            raise RuntimeError(f"{path.name}: yinelenen slug")
        try:
            definition = Definition.from_dict(raw).validated(max_tools)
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
