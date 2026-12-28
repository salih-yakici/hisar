"""Cevabın yapısı (ADR-050, AHD): boş cevap ve geçersiz araç argümanı. Modelin cevap metni okunmaz: iş, dosya ve onay
kanıtı koşunun kaydındadır. Kullanılamaz cevabı `AnswerCheck` katmanı istisnaya çevirir, aynı isteği çerçevenin
`ModelRetryMiddleware`'i yeniden gönderir (`harness.turn_layers`). Yazma iletilerinin iç işaretleri de burada."""
from __future__ import annotations

import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage

from hisar_core.json_values import is_object
from modules.harness.services.gateway_model import answered_by

# Tur sınırında model denemelere rağmen boş döndü (ölçüm 2026-10-31): kullanıcı boş ekran görmez
TURN_LIMIT_NOT_FINISHED = "Araç kullanma hakkım doldu ve işi tamamlayamadım. İsteği daraltıp yeniden deneyebilirsin."
# Yazma işlemi onaya alınınca sistemin yazdığı cevap (`run_resume.py`); model metin yazdıysa onunki kalır
AWAITING_APPROVAL = "Bu işlem için onayın gerekiyor; aşağıdaki karttan onayla ya da vazgeç."
# Yürütülmüş yazma iletisinin işareti (`additional_kwargs`; YI): iç, modele gitmez, dış thread dökümünden ayıklanır
EXECUTED_WRITE = "hisar_executed_write"
# Sonucu bilinmeyen yazmanın iletisi (CY): yürütülmüş sayılmaz, "yapmadım" da denmez; aynı kuralla iç
UNKNOWN_WRITE = "hisar_unknown_write"
WRITE_MARKS = frozenset({EXECUTED_WRITE, UNKNOWN_WRITE})
# Plan aracının cevaba eklenen notu, kendi iletisinde: kurtarılan koşu aynı notu ekler (CY); aynı kuralla iç
PLAN_NOTICE = "hisar_plan_notice"
INNER_KEYS = WRITE_MARKS | {PLAN_NOTICE}


def marked_message(content: str, *, tool_call_id: str, name: str, executed: bool, unknown: bool) -> ToolMessage:
    """Alt koşusunun yazmasını köke taşıyan araç iletisi (`ask_assistant`, `sub_task`, plan): yürütülmüş (YI) ve
    sonucu bilinmeyen (CY) yazmanın işaretleri; yazma yoksa işaretsiz."""
    marks = {**({EXECUTED_WRITE: True} if executed else {}), **({UNKNOWN_WRITE: True} if unknown else {})}
    return ToolMessage(content=content, tool_call_id=tool_call_id, name=name, additional_kwargs=marks)


def executed_write(messages: Sequence[BaseMessage]) -> bool:
    """Konuşmada gerçekten yürütülmüş bir yazma var mı (`WriteGate`'in yürütme satırının işareti; ret, not, kural
    reddi ve kuru çalıştırma işaretsiz). Pencere konuşmanın tamamı (K5)."""
    return any(isinstance(m, ToolMessage) and m.additional_kwargs.get(EXECUTED_WRITE) and m.status != "error"
               for m in messages)


def unknown_write(messages: Sequence[BaseMessage]) -> bool:
    """Bu koşunun (son kullanıcı iletisinden sonrası) son yazmasının sonucu bilinmiyor mu (CY). Aynı turda biri
    yürütülmüş, biri bilinmeyen iki yazmada evet. Sonraki turda yürütülen yazma bilinmeyeni kapatır."""
    marks: set[str] = set()
    for m in reversed(messages):
        if isinstance(m, ToolMessage):
            marks |= WRITE_MARKS & m.additional_kwargs.keys()
        elif marks or isinstance(m, HumanMessage):
            break
    return UNKNOWN_WRITE in marks


def response_problem(message: AIMessage | None, *, limited: bool) -> str | None:
    """Modelin cevabı kullanılabilir mi, yalnız yapısından: metin de araç çağrısı da yok ya da araç argümanı geçersiz.
    Tur sınırında araç çağrıları atılır, yalnız metin sayılır."""
    if message is None:
        return "empty"
    has_text = bool(_text(message).strip())
    if limited:
        return None if has_text else "empty_final"
    if message.invalid_tool_calls:
        return "invalid_args"
    return None if has_text or message.tool_calls else "empty"


def _text(message: AIMessage) -> str:
    return message.content if isinstance(message.content, str) else "".join(
        str(p.get("text", "")) if is_object(p) else str(p) for p in message.content)


class UnusableAnswerError(Exception):
    """Modelin cevabı kullanılamaz (`response_problem`); yeniden denemenin tek nedeni. İçerik taşımaz."""


@dataclass
class Turn:
    """Tek model turunun denemeleri arasında taşınan bilgi; `HisarMiddleware` her turda yenisini isteğin durumuna koyar
    (nesnede ve checkpoint'te tutulmaz, Ç3)."""
    limited: bool = False                                      # araç hakkı bitti: araç çağrısı sayılmaz
    problems: list[str] = field(default_factory=list[str])     # kullanılamayan denemelerin nedenleri


TURN = "hisar_turn"


class AnswerCheck(AgentMiddleware):
    """Her denemenin kullanımını ve içeriksiz izini yazar (`model`, `retry`), kullanılamaz cevapta istisna yükseltir."""

    def __init__(self, on_response: Callable[[AIMessage], None], on_event: Callable[[str, dict[str, Any]], None]
                 ) -> None:
        super().__init__()
        self._on_response, self._on_event = on_response, on_event

    async def awrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], Awaitable[ModelResponse]]
                               ) -> ModelResponse:
        state: dict[str, Any] = dict(request.state)
        turn: Turn = state[TURN]
        if turn.problems:
            self._on_event("retry", {"reason": turn.problems[-1]})
        started = time.monotonic()
        response = await handler(request)
        last = next((m for m in reversed(response.result) if isinstance(m, AIMessage)), None)
        for message in response.result:
            if isinstance(message, AIMessage):
                self._on_response(message)            # yeniden denemelerin token'ı da sayılır
        usage = (last.usage_metadata or {}) if last is not None else {}
        problem = None if response.structured_response is not None else response_problem(last, limited=turn.limited)
        self._on_event("model", {
            "ms": int((time.monotonic() - started) * 1000), "tokens": int(usage.get("total_tokens") or 0),
            "fallback": last is not None and from_fallback(last, request.model),
            "tools": len(last.tool_calls) if last is not None else 0, **({"problem": problem} if problem else {})})
        if problem:
            turn.problems.append(problem)
            raise UnusableAnswerError
        return response


def from_fallback(message: AIMessage, model: Any) -> bool:
    """Cevabı asıl model değil yedek mi verdi (cevabın taşıdığı model adından)."""
    return answered_by(message) not in (None, getattr(model, "model_name", None))
