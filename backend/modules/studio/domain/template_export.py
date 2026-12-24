"""Asistanı katalog şablonu olarak dışa aktarma (SD): tanım → `catalog/<ad>.yaml` sözlüğü. Saf; IO yok.

Kurumun kendi işlemi (owner / admin): kuruma özgü parçalar çıkarılır — koleksiyonlar, bağlantılar (MCP / REST) ve
yazma ayarları, alt asistanlar, erişim grupları, kurumun kendi skill'leri, gelişmiş model ayarları (MAY; modele bağlı,
şablon taşımaz). Katalog kartından kurulmuş bağlantıların yalnızca kart adı önerilir (adres, belirteç, bağlantı adı
yok). Kurum adı yazılmaz. Sonuç katalog yükleyicisinin kurallarından geçmeli (`catalog_files.load_catalog`): slug,
ad / açıklama, tanım doğrulaması.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from hisar_core.errors import AppError
from modules.studio.contract import DEFAULT_PLAN_MODE, DEFAULT_RETRIEVAL_MODE, SLUG_PATTERN, Definition

DESCRIPTION_TODO = "Açıklama yazılacak (dışa aktarılan asistanın açıklaması boştu)."


@dataclass(frozen=True)
class TemplateExport:
    document: dict[str, Any]                         # catalog/<slug>.yaml içeriği (anahtar sırası katalogdaki gibi)
    dropped: dict[str, int] = field(default_factory=dict[str, int])  # tür → sayı (ad yok)
    cards: tuple[str, ...] = ()                     # önerilen bağlantılar: yalnızca katalog kartı adları


def export_template(slug: str, name: str, description: str | None, definition: Definition, *,
                    catalog_skills: frozenset[str], cards: tuple[str, ...], collections: int, groups: int,
                    max_tools: int) -> TemplateExport:
    if not SLUG_PATTERN.match(slug):
        raise AppError("template_export_invalid", 422, "Asistanın kısa adı şablon adı olarak kullanılamıyor")
    d = definition
    skills = tuple(s for s in d.skills if s in catalog_skills)
    dropped = {k: v for k, v in {
        "koleksiyon": collections, "bağlantı": len(d.mcp), "alt asistan": len(d.delegates),
        "erişim grubu": groups, "kurumun skill'i": len(d.skills) - len(skills),
        "yazma ayarı": int(d.mcp_write or d.api_write != "off"),
    }.items() if v}
    clean = Definition(d.model, d.system_prompt, d.tools, d.temperature, d.output_format, d.max_tool_calls, skills,
                       code_exec=d.code_exec, code_network=d.code_network, plan_mode=d.plan_mode, workflow=d.workflow,
                       task_memory=d.task_memory, browser=d.browser, browser_read_only=d.browser_read_only,
                       subtasks=d.subtasks,
                       plan_approval=d.plan_approval, user_memory=d.user_memory,
                       assistant_memory=d.assistant_memory, voice=d.voice, retrieval_mode=d.retrieval_mode,
                       outcome=d.outcome, context_keep_pct=d.context_keep_pct)
    try:
        clean = clean.validated(max_tools, catalog_skills)     # katalog yükleyicisiyle aynı denetim
    except AppError as exc:
        raise AppError("template_export_invalid", 422, f"Şablon geçerli değil: {exc.message}") from None
    doc: dict[str, Any] = {
        "slug": slug, "version": 1, "name": name.strip(),
        "description": (description or "").strip() or DESCRIPTION_TODO,
        "category": "Genel", "document_types": [], "example_questions": [], "verified": False,
        "model": clean.model, "temperature": clean.temperature, "output_format": clean.output_format,
        "max_tool_calls": clean.max_tool_calls, "tools": list(clean.tools), "skills": list(clean.skills),
        "code_exec": clean.code_exec,
    }
    if clean.plan_mode != DEFAULT_PLAN_MODE:                    # plan modu ve iş akışı (PY); kapalı / boş yazılmaz
        doc["plan_mode"] = str(clean.plan_mode)
    if clean.workflow:
        doc["workflow"] = [w.to_dict() for w in clean.workflow]
    for flag in ("code_network", "browser", "browser_read_only", "task_memory", "subtasks", "plan_approval",
                 "user_memory", "assistant_memory"):
        if getattr(clean, flag):
            doc[flag] = True
    if clean.retrieval_mode != DEFAULT_RETRIEVAL_MODE:          # varsayılan yazılmaz (tanım sözlüğüyle aynı)
        doc["retrieval_mode"] = str(clean.retrieval_mode)
    if clean.outcome is not None:                                # görüşme sonucu şeması (ADR-100); şablonla taşınır
        doc["outcome"] = clean.outcome.to_dict()
    if clean.context_keep_pct is not None:                       # boş: kurum ayarı, yazılmaz (tanım sözlüğüyle aynı)
        doc["context_keep_pct"] = clean.context_keep_pct
    doc["system_prompt"] = clean.system_prompt
    return TemplateExport(doc, dropped, tuple(dict.fromkeys(c for c in cards if c)))
