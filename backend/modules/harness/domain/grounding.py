"""Kaynak koruması (docs/07 › Kaynaksız cevap, RM): sabit "bulunamadı" cevabının tek kuralı. Akış (`RunState`) ve son
cevap (`finish_answer`) aynı kararı buradan alır. Saf.

Koruma yalnızca doküman araması ya da okuması bu koşuda koştuysa uygulanır: aramasız turda korunacak bir doküman
iddiası yoktur (TL kararı, RM). "Koştu" adımlardan okunur; kurtarılan koşuda önceki adımlar geri yüklenir.
`needs_documents`: cevabın dokümana dayanması gerekiyor mu (AKK). Varsayılanı yoktur; iki çağıran koşu durumundan
açıkça geçer. Yanlışsa koruma uygulanmaz (always kipinde ön arama koşmuşken ön karar `HAYIR` dediyse; model kendisi
aramış olsa da, BB)."""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from modules.harness.domain.agent import Step
from modules.harness.domain.assistant import AssistantDefinition
from modules.harness.domain.clarify import CLARIFY_STEP
from modules.harness.domain.subtask import SUB_TASK_STEP
from modules.harness.domain.web_search import LIMIT_NOTE, WEB_SEARCH

DOCUMENT_READS = ("search_documents", "get_document")
# Kaynak üretmeden de dayanaklı cevap verebilen araçlar ve adımlar: başarılıysa koruma devreye girmez (netleştirme
# sorusu doküman iddiası değildir, PY)
GROUNDED_WITHOUT_SOURCES = ("list_documents", "calculate", CLARIFY_STEP)
GROUNDED_PREFIXES = ("mcp:", "assistant:", SUB_TASK_STEP)
# Yalnızca sonuç bulduysa dayanak (WA, ADR-107 Karar 6): sıfır sonuç boş adım; sınır, sağlayıcı ve maskeleme hatası
# başarısız adım — ikisi de dayanak sayılmaz
GROUNDED_IF_FOUND = (WEB_SEARCH,)


def searched(steps: Iterable[Step]) -> bool:
    """Bu koşuda doküman araması ya da okuması koştu mu (başarısızı da sayılır)."""
    return any(step.tool in DOCUMENT_READS for step in steps)


def _anchored(steps: Iterable[Step]) -> bool:
    return any(step.ok and (step.tool in GROUNDED_WITHOUT_SOURCES or step.tool.startswith(GROUNDED_PREFIXES)
                            or (step.tool in GROUNDED_IF_FOUND and not step.empty))
               for step in steps)


def _guarded(assistant: AssistantDefinition, sources: Sequence[Any], *, attached: bool, decided: bool) -> bool:
    """Koruma bu koşuda uygulanabilir: asistan kaynak ister, kaynak yok, ek yok, onay turu değil (ADR-040: model
    kararın sonucunu anlatır)."""
    return assistant.require_sources and not attached and not sources and not decided


def ungrounded(assistant: AssistantDefinition, steps: Sequence[Step], sources: Sequence[Any], *, attached: bool,
               decided: bool, needs_documents: bool) -> bool:
    """Sabit "bulunamadı" gerekir mi: cevap dokümana dayanmalı, koruma açık, doküman araması / okuması bu koşuda koştu,
    kaynak yok, ek yok, onay turu değil ve kaynaksız dayanaklı başarılı adım yok (list_documents, calculate, mcp:,
    assistant:, sub_task:, sonuç bulan web_search)."""
    return needs_documents and _guarded(assistant, sources, attached=attached, decided=decided) and searched(steps) \
        and not _anchored(steps)


def undecided(assistant: AssistantDefinition, steps: Sequence[Step], sources: Sequence[Any], *, attached: bool,
              decided: bool) -> bool:
    """Koruma henüz karar veremez: asistanın doküman okuma aracı var ama bu koşuda arama / okuma koşmadı ve dayanaklı
    adım yok. Model iletisi araç çağrısıyla biterse arama gelebilir; akış metni ileti bitene kadar tutar."""
    return _guarded(assistant, sources, attached=attached, decided=decided) \
        and any(tool in DOCUMENT_READS for tool in assistant.tools) and not searched(steps) and not _anchored(steps)


def web_limit_reached(steps: Iterable[Step]) -> bool:
    """Bu koşuda web araması aylık sınır yüzünden yapılamadı mı (adımın sabit iletisi; WA kabul 5): sabit "bulunamadı"
    cevabı kullanıcıya sınırı da söyler."""
    return any(step.tool == WEB_SEARCH and not step.ok and step.message == LIMIT_NOTE for step in steps)
