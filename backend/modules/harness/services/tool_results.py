"""Kayıpsız araç çıktısı (BG adım 3, K1–K4): kısaltılan ya da özetlenen araç sonucu koşunun grafik durumunda kalır,
model `read_tool_result` ile geri okur.

- Bütçe kesmesi (`BudgetEdit`) yalnızca modele giden isteği değiştirir: tam içerik durumdaki iletide durur.
- Durum temizlemesi (`token_budget.ResultClearing`, BGD sürüm 5) özetten önce bu koşunun eski araç iletilerini
  durumda yer tutucuya çevirir (çerçevenin `context_editing.cleared` işaretiyle): okuma o iletide kopyaya gider;
  temizlenmiş ileti kopyalanmaz (yer tutucu "kopya" olmaz; kopyası yoksa okuma açık hata).
- Özet (`SummarizationMiddleware`) eski iletileri durumdan siler: `ToolResultStore` özetten önce bu koşunun araç
  çıktılarının kopyasını `hisar_tool_results` alanında tutar (çerçevenin `before_model` kancası ve durum şeması, Ç3).
- Tarayıcı çıktıları ve okuma aracının kendi sonuçları kopyalanmaz, listelenmez: sayfa güncel hâliyle yeniden açılır;
  okuma sonucu iç içe başvuru doğurmaz.

`hisar_tool_results` checkpoint'te saklanan kalıcı bir kanal adıdır (§4.2.12): yeniden adlandırılmaz, kaldırılması
ekle → dağıt → kaldır sırasıyla. Alanı olmayan eski checkpoint'ten devamda okuma `messages`'tan çalışır. İçerik
loglanmaz; dış döküm (`thread_service.state_out`) yalnızca `messages`'ı verir.
"""
from __future__ import annotations

import logging
from collections.abc import Mapping, Sequence
from typing import Annotated, Any, NotRequired, TypedDict

from langchain.agents.middleware import AgentMiddleware, AgentState
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langgraph.runtime import Runtime
from langgraph.types import Overwrite

from modules.harness.domain.browser import SCHEMAS as BROWSER_TOOLS
from modules.harness.domain.context import READ_TOOL_RESULT
from modules.harness.services.gateway_model import INJECTED_PREFIX

log = logging.getLogger("hisar.agent")

RESULTS_KEY = "hisar_tool_results"       # kalıcı kanal adı (checkpoint)
UNNAMED_TOOL = "araç"
BROWSER_REF = "Araç başarısız: tarayıcı sayfaları saklanmaz; gerekiyorsa adresi yeniden aç."
UNKNOWN_REF = ("Araç başarısız: bu başvuruyla saklanan bir araç sonucu yok ({ref}). Okunabilir sonuçları görmek için "
               "ref vermeden çağır.")
NOTHING_SAVED = "Bu koşuda okunabilir araç sonucu yok."
LISTING_HEAD = "Okunabilir araç sonuçları (yalnızca cevap için gereken sonucu oku; tamamı bağlama geri gelir):"


class SavedResult(TypedDict):
    tool: str
    text: str


def _merged(old: dict[str, SavedResult], new: dict[str, SavedResult]) -> dict[str, SavedResult]:
    """Birleştiren indirgeyici: aynı turdaki paralel güncellemeler birleşir."""
    return {**old, **new}


class ToolResultsState(AgentState):
    """`{tool_call_id: {"tool": ad, "text": metin}}`; yeni girdiyle başlayan koşuda `before_agent` sıfırlar."""
    hisar_tool_results: NotRequired[Annotated[dict[str, SavedResult], _merged]]


def cleared(message: BaseMessage) -> bool:
    """Çerçevenin işareti (`response_metadata.context_editing.cleared`): içerik yer tutucu, özgünü kopyada."""
    return bool(message.response_metadata.get("context_editing", {}).get("cleared"))


def tool_calls(messages: Sequence[BaseMessage]) -> dict[str, tuple[str, dict[str, Any]]]:
    """Araç çağrısı kimliği → (araç adı, argümanlar); asistan iletilerinin çağrılarından."""
    return {str(c.get("id") or ""): (c["name"], c["args"])
            for m in messages if isinstance(m, AIMessage) for c in m.tool_calls}


def tool_name(message: ToolMessage, calls: Mapping[str, tuple[str, dict[str, Any]]]) -> str:
    """İletinin aracı: iletideki ad, yoksa (ön arama) çağrının adı."""
    return message.name or calls.get(message.tool_call_id, ("", {}))[0] or UNNAMED_TOOL


def readable(name: str) -> bool:
    """Saklanan ve okunabilen çıktı: tarayıcı ve okuma aracının kendi sonucu dışındakiler."""
    return name not in BROWSER_TOOLS and name != READ_TOOL_RESULT


def this_run(messages: Sequence[BaseMessage]) -> list[BaseMessage]:
    """Bu koşunun iletileri: son gerçek kullanıcı iletisinden (ajanın eklediği `INJECTED_PREFIX` kimlikli olmayan
    `HumanMessage`) sonrakiler. Thread'deki önceki koşuların çıktıları dışarıda kalır."""
    for i in range(len(messages) - 1, -1, -1):
        m = messages[i]
        if isinstance(m, HumanMessage) and not (m.id or "").startswith(INJECTED_PREFIX):
            return list(messages[i + 1:])
    return list(messages)


class ToolResultStore(AgentMiddleware):
    """Özetin sileceği araç çıktılarının kopyası (BG, K2): özet katmanından önce sıralanır; yalnızca yeni kopya varken
    durum güncellemesi döner (checkpointer değişen kanalın tam değerini yazar, depolama gereksiz büyümez)."""
    state_schema = ToolResultsState

    async def abefore_agent(self, state: AgentState[Any], runtime: Runtime[None]) -> dict[str, Any] | None:
        """Yeni girdiyle başlayan koşu (onaydan devam ve kurtarma bu düğümden geçmez): alan sıfırdan."""
        return {RESULTS_KEY: Overwrite({})}

    async def abefore_model(self, state: AgentState[Any], runtime: Runtime[None]) -> dict[str, Any] | None:
        saved: Mapping[str, SavedResult] = state.get(RESULTS_KEY) or {}
        messages = state["messages"]
        calls = tool_calls(messages)
        new: dict[str, SavedResult] = {}
        for m in this_run(messages):
            if isinstance(m, ToolMessage) and m.tool_call_id not in saved and not cleared(m) \
                    and readable(name := tool_name(m, calls)):
                new[m.tool_call_id] = SavedResult(tool=name, text=str(m.text))
        return {RESULTS_KEY: new} if new else None


def read_result(state: Mapping[str, Any], ref: str) -> tuple[str, bool]:
    """`read_tool_result`: `ref` verilirse saklanan metin aynen (önce durumdaki özgün ileti, yoksa kopya; K3′);
    verilmezse bu koşunun okunabilir çıktılarının listesi (başvuru, araç, karakter, bağlamdan çıktı mı). Döner:
    (modele giden metin, bulundu mu); bilinmeyen ya da tarayıcı başvurusunda açık hata metni ve False."""
    messages: Sequence[BaseMessage] = state.get("messages") or []
    saved: Mapping[str, SavedResult] = state.get(RESULTS_KEY) or {}
    calls = tool_calls(messages)
    if not ref:
        text = _listing(messages, saved, calls)
        log.info("agent.tool_result_read", extra={"chars": len(text), "found": True})
        return text, True
    message = next((m for m in messages if isinstance(m, ToolMessage) and m.tool_call_id == ref), None)
    name = tool_name(message, calls) if message is not None else saved[ref]["tool"] if ref in saved else ""
    text: str | None = None
    if message is not None and readable(name) and not cleared(message):
        text = str(message.text)
    elif ref in saved:                          # özetin sildiği ya da temizlenen ileti: kopya
        text = saved[ref]["text"]
    log.info("agent.tool_result_read", extra={"chars": len(text or ""), "found": text is not None})
    if text is not None:
        return text, True
    return (BROWSER_REF if name in BROWSER_TOOLS else UNKNOWN_REF.format(ref=ref[:100])), False


def _listing(messages: Sequence[BaseMessage], saved: Mapping[str, SavedResult],
             calls: Mapping[str, tuple[str, dict[str, Any]]]) -> str:
    present = {m.tool_call_id: m for m in messages if isinstance(m, ToolMessage) and not cleared(m)}
    rows = [(ref, item["tool"], len(item["text"]), ref not in present) for ref, item in saved.items()]
    rows += [(m.tool_call_id, name, len(str(m.text)), False) for m in this_run(messages)
             if isinstance(m, ToolMessage) and m.tool_call_id not in saved and not cleared(m)
             and readable(name := tool_name(m, calls))]
    if not rows:
        return NOTHING_SAVED
    return "\n".join([LISTING_HEAD, *(f"- ref={ref} · {tool} · {chars} karakter{' · bağlamdan çıktı' if gone else ''}"
                                       for ref, tool, chars, gone in rows)])
