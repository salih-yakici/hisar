"""Planlayıcının gördüğü konuşma (PY, GNS; docs/07 › Planla-yürüt › Turun sonuçları).

İki görünüm var. **Araçsız konuşma** (`conversation`): kullanıcı iletileri ve asistanın metin cevapları; "bir kez sor"
kuralı ve soru metnini yazan çağrı yalnızca bunu kullanır. **Turun sonuçlarıyla** (`planner_view`): konuşma + bu turun
araç çağrısı / sonucu çiftleri, `tool` rolünde (veri bloğu değil: koruma son kullanıcı iletisini, yani soruyu yargılar).
Onaysız yazabilen koşuda ve plan onaylı gömülüde ikinci görünüm verilmez (`policy.planner_sees_results`).
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from langchain_core.messages import AIMessage, AnyMessage, BaseMessage, HumanMessage, ToolMessage

from modules.harness.domain import run_trail
from modules.harness.domain.agent import Step
from modules.harness.domain.context import READ_TOOL_RESULT
from modules.harness.domain.prompt import SKILL_TOOL
from modules.harness.services.context_summary import recent
from modules.harness.services.harness_tools import CURRENT_TIME
from modules.harness.services.long_memory import PROPOSE_MEMORY, REMEMBER, REMEMBER_USER
from modules.harness.services.token_budget import TOKEN_COUNTER, compact_tool_results
from modules.harness.services.tool_results import cleared
from modules.harness.services.tool_setup import SEARCH_TOOLS

# Başarılı bitse de isteğe dayanak olmayan adımlar: saat, geri okuma, araç arama, yöntem okuma, belleğe yazma
_NO_SUPPORT = frozenset({CURRENT_TIME, READ_TOOL_RESULT, SEARCH_TOOLS, SKILL_TOOL, "skill", REMEMBER, REMEMBER_USER,
                         PROPOSE_MEMORY})


@dataclass(frozen=True)
class PlannerView:
    """`results`: planlayıcı bu turun araç sonuçlarını görüyor. `supported`: içeriği görünen sonuçlardan başarılı ve
    isteğe dayanak olanların sayısı (`ready` yalnızca bununla geçerli)."""
    messages: list[BaseMessage]
    results: bool = False
    supported: int = 0


def turn_start(messages: Sequence[BaseMessage]) -> int:
    """Bu turun ilk iletisinin yeri: son kullanıcı iletisinden sonrası."""
    return next((i + 1 for i in range(len(messages) - 1, -1, -1) if isinstance(messages[i], HumanMessage)), 0)


def conversation(messages: Sequence[AnyMessage]) -> list[BaseMessage]:
    """Kullanıcı iletileri ve asistanın metin cevapları (araç turları yok)."""
    return [m for m in messages if isinstance(m, HumanMessage)
            or (isinstance(m, AIMessage) and not m.tool_calls and isinstance(m.content, str) and m.content.strip())]


def planner_view(messages: Sequence[AnyMessage], room: int, *, results: bool) -> PlannerView:
    """Planlayıcının görünümü. Eski sonuçlar bütçeye sığana kadar kısaltılır (`compact_tool_results`); son sonuç tek
    başına sığmıyorsa sonuçlar hiç verilmez, soru kaybolmaz. Koşan araç turu (planın kendi çağrısı ve kardeşleri)
    henüz tamamlanmadı: çağrısını `recent` düşürür (`end_on`), sınırda reddedilen kardeşlerin iletisi de girmez."""
    blind = PlannerView(recent(conversation(messages), room))
    at = turn_start(messages)
    turn = list(messages[at:])
    running = next((m for m in reversed(turn) if isinstance(m, AIMessage)), None)
    ids = {c["id"] for c in running.tool_calls} if running is not None else set[str | None]()
    turn = [m for m in turn if not (isinstance(m, ToolMessage) and m.tool_call_id in ids)]
    if not results or not any(isinstance(m, ToolMessage) for m in turn):
        return blind
    full: list[BaseMessage] = [*conversation(messages[:at]), *turn]
    full = recent(full, TOKEN_COUNTER(full))       # koşan çağrı kısaltmadan önce düşer: son sonuç "son tur" sayılsın
    short, _ = compact_tool_results(full, room)
    seen = recent(short, room)
    if not seen:
        return blind
    return PlannerView(seen, True, sum(1 for original, shown in zip(full, short, strict=True) if original is shown
                                       and isinstance(shown, ToolMessage) and _supports(shown)))


def _supports(message: ToolMessage) -> bool:
    """Başarılı sonuç mu: metinden değil, iletinin taşıdığı koşu adımından (`run_trail`; ön aramada da var)."""
    return message.status != "error" and not cleared(message) and any(
        _successful(s) for s in run_trail.unpack(message.artifact)[0])


def _successful(step: Step) -> bool:
    """Hata, boş sonuç, bekleyen ya da reddedilen işlem ve kuru çalıştırma başarılı sayılmaz; alt görev ve alt
    asistan, adımı varsa ancak onlardan biri başarılıysa."""
    if not step.ok or step.empty or step.pending or step.dry_run:
        return False
    if step.tool in _NO_SUPPORT or step.tool.startswith("skill:"):
        return False
    return not step.children or any(_successful(c) for c in step.children)
