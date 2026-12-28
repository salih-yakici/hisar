"""Cevabın yapısı (ADR-050, AHD): boş cevap ve geçersiz araç argümanı; düzeltme ipuçları. Modelin cevap metni
okunmaz: iş, dosya ve onay kanıtı koşunun kaydındadır. Yazma iletilerinin iç işaretleri de burada. `HisarMiddleware`
(`harness.py`) ve `run_resume.py` kullanır."""
from __future__ import annotations

from collections.abc import Sequence

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage

from hisar_core.json_values import is_object

# İpucu kullanıcı iletisi biçiminde gider: model onu kullanıcının sözü sanıp özür diliyordu (ölçüm 2026-10-31)
HINT_NOTE = "[Sistem notu, kullanıcı yazmadı. Özür dileme, bu nottan söz etme; doğrudan cevap ver.] "
HINTS = {
    "empty": "Önceki cevabın boştu. Gerekiyorsa uygun aracı çağır; değilse kullanıcıya Türkçe, kısa bir cevap yaz.",
    "invalid_args": "Önceki araç çağrının argümanı geçerli bir JSON nesnesi değildi. Aracı şemasına uygun, geçerli "
                    "JSON argümanla yeniden çağır.",
    "empty_final": "Araç kullanma hakkın bitti. Elindeki bilgilerle kullanıcıya Türkçe, kısa bir cevap yaz; bilgi "
                   "yetmiyorsa bunu söyle.",
}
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
