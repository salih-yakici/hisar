"""Planlayıcının gördüğü konuşma (PY, GNS; docs/07 › Planla-yürüt › Turun sonuçları).

İki görünüm var. **Araçsız konuşma** (`conversation`): kullanıcı iletileri ve asistanın metin cevapları; "bir kez sor"
kuralı ve soru metnini yazan çağrı yalnızca bunu kullanır. **Turun sonuçlarıyla** (`planner_view`): konuşma + bu turun
araç çağrısı / sonucu çiftleri, `tool` rolünde (veri bloğu değil: koruma son kullanıcı iletisini, yani soruyu yargılar).
Onaysız yazabilen koşuda ve plan onaylı gömülüde ikinci görünüm verilmez (`policy.planner_sees_results`).
Bu koşuda üretilen konuşma özeti araç verisi taşır ve konuşmayı durumdan siler: araçsız konuşmaya girmez, o koşuda
araçsız konuşma koşunun başındakidir (`run_start`).
"""
from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, cast

from langchain_core.messages import AIMessage, AnyMessage, BaseMessage, HumanMessage, ToolMessage
from langgraph.types import StateSnapshot

from hisar_core.json_values import as_object
from modules.harness.domain import run_trail
from modules.harness.domain.agent import Step
from modules.harness.domain.context import READ_TOOL_RESULT
from modules.harness.domain.prompt import SKILL_TOOL
from modules.harness.services.answer_checks import WRITE_MARKS
from modules.harness.services.context_summary import is_run_summary, recent
from modules.harness.services.harness_tools import CURRENT_TIME
from modules.harness.services.long_memory import PROPOSE_MEMORY, REMEMBER, REMEMBER_USER
from modules.harness.services.token_budget import TOKEN_COUNTER, compact_tool_results
from modules.harness.services.tool_results import cleared
from modules.harness.services.tool_setup import SEARCH_TOOLS

# Başarılı bitse de isteğe dayanak olmayan adımlar: saat, belge listesi, geri okuma, araç arama, yöntem okuma, belleğe
# yazma
_NO_SUPPORT = frozenset({CURRENT_TIME, "list_documents", READ_TOOL_RESULT, SEARCH_TOOLS, SKILL_TOOL, "skill", REMEMBER,
                         REMEMBER_USER, PROPOSE_MEMORY})
# Boş dönmesi "arandı, bulunamadı" sayılmayan dosya adımları; dolu dosya dayanaktır
_NO_SEARCH = frozenset({"list_files", "read_file"})
# Gözden geçiriciye giden sonucun işaretleri (KDT2)
FAILED_MARK, CUT_MARK = "hata", "kesilmiş"


@dataclass(frozen=True)
class PlannerView:
    """`results`: planlayıcı bu turun araç sonuçlarını görüyor. `supported`: içeriği görünen sonuçlardan başarılı ve
    isteğe dayanak olanların sayısı. `nothing_found`: turun bütün aramaları çalıştı ve boş döndü (KDT). `ready` ancak bu
    ikisinden biriyle geçerli. `shortened`: metni yer tutucuya çevrilen sonuçların çağrı kimlikleri; `room`: görünümün
    sığdırıldığı bütçe (token). `too_large`: turun sonucu vardı ama sığmadığı için verilmedi."""
    messages: list[BaseMessage]
    results: bool = False
    supported: int = 0
    nothing_found: bool = False
    shortened: frozenset[str] = frozenset()
    room: int = 0
    too_large: bool = field(default=False, compare=False)      # yalnızca kayıt için: görünümün içeriği değil


@dataclass(frozen=True)
class RunStart:
    """Koşunun başı: araçsız konuşma (kullanıcının bu turdaki sorusuyla biter) ve thread'de o an zaten duran
    iletilerin kimlikleri."""
    talk: tuple[BaseMessage, ...] = ()
    known: frozenset[str | None] = frozenset()


async def run_start(agent: Any, config: dict[str, Any], request: Sequence[BaseMessage]) -> RunStart:
    """Checkpoint'li koşuda koşunun girdi checkpoint'inden (thread'in o andaki durumu + girdi; çerçevenin durum geçmişi,
    `source: input`; onaydan devam yeni girdi checkpoint'i açmaz), checkpoint'siz koşuda isteğin iletilerinden
    (`request`; onaydan devamda boş, orada konuşma yoktur)."""
    if agent.checkpointer is None:
        return RunStart(tuple(conversation(request)))
    history: AsyncIterator[StateSnapshot] = agent.aget_state_history(config, filter={"source": "input"}, limit=1)
    async for start in history:
        given = [m for task in start.tasks
                 for m in cast("Sequence[BaseMessage]", as_object(task.result).get("messages") or ())]
        before = cast("Sequence[BaseMessage]", as_object(start.values).get("messages") or ())
        return RunStart(tuple(conversation([*before, *given])), frozenset(m.id for m in before))
    return RunStart(tuple(conversation(request)))


def turn_start(messages: Sequence[BaseMessage]) -> int:
    """Bu turun ilk iletisinin yeri: son kullanıcı iletisinden sonrası."""
    return next((i + 1 for i in range(len(messages) - 1, -1, -1) if isinstance(messages[i], HumanMessage)), 0)


def conversation(messages: Sequence[BaseMessage]) -> list[BaseMessage]:
    """Kullanıcı iletileri ve asistanın metin cevapları (araç turları yok)."""
    return [m for m in messages if isinstance(m, HumanMessage)
            or (isinstance(m, AIMessage) and not m.tool_calls and isinstance(m.content, str) and m.content.strip())]


def planner_view(messages: Sequence[AnyMessage], room: int, *, results: bool,
                 start: RunStart | None = None) -> PlannerView:
    """Planlayıcının görünümü. Eski sonuçlar bütçeye sığana kadar kısaltılır (`compact_tool_results`); son sonuç tek
    başına sığmıyorsa sonuçlar hiç verilmez, soru kaybolmaz. Koşan araç turu (planın kendi çağrısı ve kardeşleri)
    henüz tamamlanmadı: çağrısını `recent` düşürür (`end_on`), sınırda reddedilen kardeşlerin iletisi de girmez.
    `start`: durumda özet varken koşunun başı. Konuşma bulunamazsa görünüm boştur (planlayıcı çağrılmaz)."""
    start = start or RunStart()
    summary = [m for m in messages if is_run_summary(m) and m.id not in start.known]
    messages = [m for m in messages if m not in summary]
    if summary and not start.talk:
        return PlannerView([])
    blind = PlannerView(recent(start.talk if summary else conversation(messages), room))
    if summary and not any(isinstance(m, HumanMessage) for m in messages):      # özet baştan keser: soru da gitti
        messages = [cast(AnyMessage, start.talk[-1]), *messages]
    at = turn_start(messages)
    turn = list(messages[at:])
    running = next((m for m in reversed(turn) if isinstance(m, AIMessage)), None)
    ids = {c["id"] for c in running.tool_calls} if running is not None else set[str | None]()
    turn = [m for m in turn if not (isinstance(m, ToolMessage) and m.tool_call_id in ids)]
    if not results or not any(isinstance(m, ToolMessage) for m in turn):
        return blind
    full: list[BaseMessage] = [*summary, *conversation(messages[:at]), *turn]
    full = recent(full, TOKEN_COUNTER(full))       # koşan çağrı kısaltmadan önce düşer: son sonuç "son tur" sayılsın
    short, _ = compact_tool_results(full, room)
    seen = recent(short, room)
    if not seen:
        return replace(blind, too_large=True)
    whole = not summary and len(ids) == 1 and all(
        original is shown and shown in seen for original, shown in zip(full, short, strict=True)
        if isinstance(shown, ToolMessage))         # özet, kısaltma, düşen sonuç ya da süren kardeş çağrı yok
    return PlannerView(seen, True, sum(1 for original, shown in zip(full, short, strict=True) if original is shown
                                       and isinstance(shown, ToolMessage) and _supports(shown)),
                       whole and _nothing_found([m for m in turn if isinstance(m, ToolMessage)]),
                       frozenset(shown.tool_call_id for original, shown in zip(full, short, strict=True)
                                 if original is not shown and isinstance(shown, ToolMessage)), room)


def turn_results(view: PlannerView, limit: int) -> list[BaseMessage]:
    """Gözden geçiricinin gördüğü (KDT2): bu turun isteği ve tamamlanmış araç çağrısı / sonucu çiftleri, `tool`
    rolünde. Konuşma özeti (o da kullanıcı iletisidir), önceki turlar ve modelin ara metni girmez. Metin `limit`
    karakterde kesilir; kesilen, kısaltılan ya da temizlenen sonuç "kesilmiş", başarısız olan "hata" işareti taşır."""
    asked = [i for i, m in enumerate(view.messages) if isinstance(m, HumanMessage) and not is_run_summary(m)]
    if not view.results or not asked:
        return []
    turn = view.messages[asked[-1] + 1:]
    finished = {m.tool_call_id for m in turn if isinstance(m, ToolMessage)}
    out: list[BaseMessage] = [view.messages[asked[-1]]]
    for m in turn:
        if isinstance(m, ToolMessage):
            out.append(_labelled(m, limit, shortened=m.tool_call_id in view.shortened or cleared(m)))
        elif isinstance(m, AIMessage) and (calls := [c for c in m.tool_calls if c["id"] in finished]):
            out.append(AIMessage(content="", tool_calls=calls))
    return out


def _labelled(message: ToolMessage, limit: int, *, shortened: bool) -> ToolMessage:
    text = str(message.text)
    failed = (message.status == "error" or any(not s.ok for s in run_trail.unpack(message.artifact)[0])) \
        and not text.startswith(f"[{FAILED_MARK}]")          # araç katmanı çoğu hatayı zaten böyle etiketler
    marks = [mark for mark, on in ((FAILED_MARK, failed), (CUT_MARK, shortened or len(text) > limit)) if on]
    return ToolMessage(content="".join(f"[{mark}]\n" for mark in marks) + text[:limit],
                       tool_call_id=message.tool_call_id, name=message.name)


def _supports(message: ToolMessage) -> bool:
    """Başarılı sonuç mu: metinden değil, iletinin taşıdığı koşu adımından (`run_trail`; ön aramada da var)."""
    return message.status != "error" and not cleared(message) and any(
        _successful(s) for s in run_trail.unpack(message.artifact)[0])


def _nothing_found(results: Sequence[ToolMessage]) -> bool:
    """Turun aramaları hatasız bitti ve hepsi boş mu (KDT şart b), alt görev ve alt asistanın adımları dahil. Yazma
    taşıyan ya da adımı okunamayan ileti, hata, bekleyen işlem ve kuru çalıştırma varsa hayır; dayanak sayılmayan adım
    (belge listesi, saat) ve boş dosya / dosya listesi tek başına arama değildir."""
    steps: list[Step] = []
    for m in results:
        own = run_trail.unpack(m.artifact)[0]
        if not own or m.status == "error" or cleared(m) or WRITE_MARKS & m.additional_kwargs.keys():
            return False
        steps += own
    leaves: list[Step] = []
    while steps:
        step = steps.pop()
        if not step.ok or step.pending or step.dry_run:
            return False
        steps += step.children
        if not step.children and not _no_support(step):
            leaves.append(step)
    return all(s.empty for s in leaves) and any(s.tool not in _NO_SEARCH for s in leaves)


def _no_support(step: Step) -> bool:
    return step.tool in _NO_SUPPORT or step.tool.startswith("skill:")


def _successful(step: Step) -> bool:
    """Hata, boş sonuç, bekleyen ya da reddedilen işlem ve kuru çalıştırma başarılı sayılmaz; alt görev ve alt
    asistan, adımı varsa ancak onlardan biri başarılıysa."""
    if not step.ok or step.empty or step.pending or step.dry_run:
        return False
    if _no_support(step):
        return False
    return not step.children or any(_successful(c) for c in step.children)
