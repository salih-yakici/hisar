"""Asistan tanımı ve katalog şablonu (docs/03 › Asistan tanımı şeması, docs/07).

portal-api doğrular ve saklar; agent-service çalıştırır — şema tek yerde.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from uuid import UUID

import yaml

from hisar_core.errors import AppError
from hisar_core.skills import Skill, load_skills, select  # noqa: F401 — yeniden ihraç (çağıranlar değişmez)

BUILTIN_TOOLS = ("search_documents", "list_documents", "get_document", "calculate")
MODELS = ("strong", "medium")                    # takma ad (ANAYASA §7.5)
OUTPUT_FORMATS = ("markdown", "text")
SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$")
PROMPT_MAX = 8000
NAME_MAX = 80
DESCRIPTION_MAX = 500
MAX_TOOL_CALLS = 8
MAX_SKILLS = 6
# Kiracı asistanına verilemez: yerleşik asistan ve kaydedilmemiş taslak (docs/03)
INSTALLED_AGENT = re.compile(r"agent:[a-z0-9][a-z0-9-]{1,62}")   # pazaryerinden kurulu ajan (MP adım 4)
RESERVED_SLUGS = frozenset({"dokuman-asistani", "genel-asistan", "taslak"})
DRAFT_SLUG = "taslak"


MAX_MCP = 100                                     # üst sınır; kurumun sınırı `mcp_per_assistant` (ADR-048)
API_WRITE_MODES = ("off", "approve", "auto")     # API'de yazma (ADR-046): kapalı / uygulama onaylar / listede otomatik
MAX_AUTO_TOOLS = 20
TOOL_NAME = re.compile(r"[A-Za-z0-9_.:-]{1,120}")
MCP_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{1,30}[a-z0-9]")
MAX_DELEGATES = 5                                 # üst sınır; kurumun sınırı `delegates_per_assistant` (ADR-047)
DELEGATE_WHEN_MAX = 300


@dataclass(frozen=True)
class Delegate:
    """Alt asistan (ADR-047): kurumun yayınlanmış başka bir asistanı, `asistana_sor` aracıyla çağrılır."""
    assistant: str            # kısa ad
    when: str                 # ne zaman çağrılacağı (modele araç açıklaması olarak gider)


@dataclass(frozen=True)
class Definition:
    model: str
    system_prompt: str
    tools: tuple[str, ...]
    temperature: float = 0.2
    output_format: str = "markdown"
    max_tool_calls: int = MAX_TOOL_CALLS
    skills: tuple[str, ...] = ()          # skill deposu (ADR-045): platform ya da kurumun yayınlanmış skill'leri
    mcp: tuple[str, ...] = ()             # kiracının onaylı MCP bağlantılarının kısa adları (ADR-021)
    stream: bool = True                   # cevap yazıldıkça akar (platform CHAT_STREAMING kapalıysa etkisiz)
    # Onaylı yazma (ADR-040): bağlantıların yazma araçları portal sohbetinde, kullanıcı onayıyla çalışır
    mcp_write: bool = False
    # Kod çalıştırma (ADR-042): sandbox'ta Python / komut, dosya üretimi. Varsayılan kapalı; portal ve önizlemede
    code_exec: bool = False
    # API'de yazma (ADR-046): yalnızca onaylı yazma açıkken anlamlı; `auto`: listedeki araçlar onaysız çalışır
    api_write: str = "off"
    api_auto_tools: tuple[str, ...] = ()
    delegates: tuple[Delegate, ...] = ()  # alt asistanlar (ADR-047): derinlik 1, yazma yok
    # Sandbox ağ çıkışı (ADR-053): kod çalıştırma açıkken kurumun izin listesindeki alanlara HTTPS. Kapalıyken
    # sözlükte yer almaz (eski tanımların parmak izi değişmesin)
    code_network: bool = False

    def to_dict(self) -> dict:
        d = {**asdict(self), "tools": list(self.tools), "skills": list(self.skills), "mcp": list(self.mcp),
             "api_auto_tools": list(self.api_auto_tools),
             "delegates": [{"assistant": d.assistant, "when": d.when} for d in self.delegates]}
        if not self.code_network:
            d.pop("code_network")
        return d

    @classmethod
    def from_dict(cls, d: dict) -> Definition:
        return cls(model=str(d.get("model", "strong")), system_prompt=str(d.get("system_prompt", "")),
                   tools=tuple(d.get("tools") or ()), temperature=float(d.get("temperature", 0.2)),
                   output_format=str(d.get("output_format", "markdown")),
                   max_tool_calls=int(d.get("max_tool_calls", MAX_TOOL_CALLS)),
                   skills=tuple(d.get("skills") or ()), mcp=tuple(d.get("mcp") or ()),
                   stream=bool(d.get("stream", True)), mcp_write=bool(d.get("mcp_write", False)),
                   code_exec=bool(d.get("code_exec", False)), api_write=str(d.get("api_write") or "off"),
                   api_auto_tools=tuple(d.get("api_auto_tools") or ()),
                   delegates=tuple(Delegate(str(x.get("assistant", "")), str(x.get("when", "")))
                                   for x in d.get("delegates") or () if isinstance(x, dict)),
                   code_network=bool(d.get("code_network", False)))

    def validated(self, max_tools: int, known_skills: frozenset[str] | set[str] | None = None,
                  known_mcp: frozenset[str] | set[str] | None = None, max_mcp: int = MAX_MCP,
                  models: frozenset[str] | None = None) -> Definition:
        """Kullanıcı girdisi → temiz tanım; kural dışı → AppError(validation_error / tool_limit_reached).
        `models`: kurumun seçebileceği roller (inference kataloğu, H18); verilmezse yerleşik roller."""
        prompt = unicodedata.normalize("NFC", self.system_prompt).strip()
        if not prompt or len(prompt) > PROMPT_MAX:
            raise AppError("validation_error", 422, f"Sistem promptu 1–{PROMPT_MAX} karakter olmalı")
        allowed = models if models is not None else frozenset(MODELS)
        if self.model not in allowed:
            raise AppError("validation_error", 422, f"Model: {', '.join(sorted(allowed))}")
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
        cap = min(max_mcp, MAX_MCP)
        if len(mcp) > cap or not all(MCP_SLUG.fullmatch(m) for m in mcp):
            raise AppError("validation_error", 422, f"En fazla {cap} bağlı sistem")
        if known_mcp is not None and (unknown_mcp := [m for m in mcp if m not in known_mcp]):
            raise AppError("validation_error", 422, f"Onaylı olmayan MCP bağlantısı: {', '.join(unknown_mcp)}")
        if self.api_write not in API_WRITE_MODES:
            raise AppError("validation_error", 422, f"API'de yazma: {', '.join(API_WRITE_MODES)}")
        auto = tuple(dict.fromkeys(self.api_auto_tools))
        if len(auto) > MAX_AUTO_TOOLS or not all(TOOL_NAME.fullmatch(t) for t in auto):
            raise AppError("validation_error", 422, f"Otomatik araç listesi en çok {MAX_AUTO_TOOLS} geçerli ad")
        delegates: dict[str, Delegate] = {}
        for x in self.delegates:
            slug, when = x.assistant.strip(), " ".join(unicodedata.normalize("NFC", x.when).split())
            if not (INSTALLED_AGENT.fullmatch(slug) or SLUG_PATTERN.match(slug) and slug not in RESERVED_SLUGS):
                raise AppError("delegate_invalid", 422, f"Geçersiz alt asistan: {slug[:60]}")
            if not when or len(when) > DELEGATE_WHEN_MAX:
                raise AppError("validation_error", 422,
                               f"Alt asistan için \"ne zaman\" 1–{DELEGATE_WHEN_MAX} karakter olmalı")
            delegates.setdefault(slug, Delegate(slug, when))
        if len(delegates) > MAX_DELEGATES:
            raise AppError("validation_error", 422, f"En fazla {MAX_DELEGATES} alt asistan")
        write = bool(self.mcp_write) and bool(mcp)
        api_write = self.api_write if write else "off"          # onaylı yazma kapalıysa API'de de yok
        return Definition(self.model, prompt, tools, round(self.temperature, 2), self.output_format,
                          self.max_tool_calls, skills, mcp, bool(self.stream), write, bool(self.code_exec),
                          api_write, auto if api_write == "auto" else (), tuple(delegates.values()),
                          code_network=bool(self.code_network) and bool(self.code_exec))


def fingerprint(definition: Definition, collection_ids: Iterable[UUID | str]) -> str:
    """Asistanın çalışan içeriğinin parmak izi (ADR-043): tanım + koleksiyonlar. Taslak yayınla aynı mı, son
    değerlendirme bu taslakla mı koştu — ikisi bununla karşılaştırılır."""
    payload = {"definition": definition.to_dict(), "collections": sorted(str(c) for c in collection_ids)}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def compose_system_prompt(definition: Definition, skills: Mapping[str, Skill],
                          snapshot: Mapping[str, object] | None = None) -> str:
    """Asistan talimatı + seçili **biçim** skill'lerinin yönergeleri. Görev skill'leri talimata girmez (yalnızca
    dizin, `skill_oku` ile yüklenir; ADR-045). Yayın sürümü skill'i kendi anlık görüntüsünden alır (`snapshot`,
    ADR-043); yoksa canlı depo. Bilinmeyen skill atlanır."""
    extra = [s.instruction for s in select(definition.skills, skills, snapshot).formats]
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
    category: str = "Genel"         # şablon seçiminde süzgeç (İK, Hukuk, Finans, …)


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
