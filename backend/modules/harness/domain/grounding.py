"""Belge araması kaynak bulamadı olgusu (docs/07 › Kaynak bulunamadı, AHD). Saf.

Yalnız olgudur (`metadata.not_found`, koşu kaydı): modelin cevabını ve akışı değiştirmez, cevabın içeriği hakkında bir
şey söylemez. Adımlardan okunur; kurtarılan koşuda önceki adımlar geri yüklenir."""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from modules.harness.domain.agent import Step
from modules.harness.domain.assistant import AssistantDefinition
from modules.harness.domain.clarify import CLARIFY_STEP
from modules.harness.domain.subtask import SUB_TASK_STEP
from modules.harness.domain.web_search import WEB_SEARCH

DOCUMENT_READS = ("search_documents", "get_document")
# Kaynak üretmeden de dayanaklı cevap verebilen araçlar ve adımlar: başarılıysa olgu yazılmaz (netleştirme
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
    """Kaynak bulamayan alt asistan (`Step.not_found`) başarılı adımdır ama dayanak değildir."""
    return any(step.ok and not step.not_found and (
        step.tool in GROUNDED_WITHOUT_SOURCES or step.tool.startswith(GROUNDED_PREFIXES)
        or (step.tool in GROUNDED_IF_FOUND and not step.empty)) for step in steps)


def no_sources(assistant: AssistantDefinition, steps: Sequence[Step], sources: Sequence[Any], *, attached: bool,
               decided: bool) -> bool:
    """Doküman araması ya da okuması bu koşuda koştu, kaynak yok ve kaynaksız dayanaklı başarılı adım da yok
    (list_documents, calculate, mcp:, assistant:, sub_task:, sonuç bulan web_search). Ekli koşuda ve onay turunda
    (ADR-040) yazılmaz."""
    return assistant.tracks_sources and not attached and not sources and not decided and searched(steps) \
        and not _anchored(steps)
