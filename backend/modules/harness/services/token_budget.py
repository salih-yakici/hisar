"""Token sayımı (ADR-032; DZ4 adım 7): langchain-core'un yaklaşık sayıcısı ve eski araç çıktılarının kısaltılması.

Sayım tahmindir (tokenizer çağrısı yok): Türkçe metinde ~3 karakter/token temkinli bir üst tahmin; sayıcı rolü,
araç çağrılarını ve araç şemalarını da sayar. Sınırın kesin bekçisi model sunucusudur (vLLM --max-model-len aşılırsa
`context_too_long`). Motorun OpenAI biçimli iletileri (dict) sayımda çerçevenin kendi dönüşümüyle
(`convert_to_messages`) iletiye çevrilir. Çerçeve tarafında (ara katmanlar) `BaseMessage` doğrudan sayılır. Geçmiş
penceresi (`trim_messages`) `context_summary.fit_history`'de: imzasındaki isteğe bağlı `TextSplitter` türü kurulu
olmadığından strict tür denetiminde bilinmeyen sayılır; bu dosya strict.
"""
from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from math import ceil
from typing import Any, cast

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.messages.utils import count_tokens_approximately

from modules.harness.domain.browser import PAGE_CLEARED
from modules.harness.domain.browser import SCHEMAS as BROWSER_TOOLS
from modules.harness.domain.context import READ_TOOL_RESULT, compacted
from modules.harness.services.tool_results import tool_calls, tool_name

TOKEN_CHARS = 3                 # karakter / token (Türkçe için temkinli)
TOKEN_COUNTER = partial(count_tokens_approximately, chars_per_token=TOKEN_CHARS, extra_tokens_per_message=4)


def compact_tool_results[M: BaseMessage](messages: Sequence[M], budget: int, step: int = 0) -> tuple[list[M], int]:
    """Bütçe aşılırsa en eski araç çıktıları yer tutucuyla değişir (kaynak numaraları ajanın kaynak listesinde kalır).
    Girdi değişmez. Döner: (iletiler, kısaltılan sayısı). İki sıra (BGD sürüm 2):

    - Birinci sıra: son turdan (son `AIMessage`'tan sonraki bütün araç iletileri: paralel sonuçlar, sınır hata
      iletileri, okuma sonucu) önceki çıktılar, en eskiden, kademe hedefine kadar. Son tur sığıyorsa korunur.
    - İkinci sıra: yalnızca toplam hâlâ bütçeyi aşıyorsa (son tur sığmıyor): son turun çıktıları en eskiden, en son
      araç iletisi hariç, **bütçeye** sığana kadar (kademe katına değil). Son `AIMessage` yoksa birinci sıra boştur,
      ikinci sıra son araç iletisi hariç bütün çıktıları kapsar (`step = 0`'da BG kuralıyla aynı; kademe verilmişse
      hedef kademe katı değil bütçedir). Yine sığmazsa çağıran `context_too_long` verir.

    `step` (kademe, token; BG): verilirse birinci sıranın kesmesi kademe katına yuvarlanır (`ceil(aşım / step) ×
    step`), en eskiden başlanarak; durum büyüdükçe kesilen küme yalnızca kademe aşılınca değişir (önek korunur).
    0: sığacak kadar.

    Yer tutucu iletiye özgüdür (BG): tamamı `read_tool_result(ref)` ile okunur. Aynı geçişte çerçevenin bir
    düzenlemesinin (sayfa temizliği) işaretlediği ileti atlanır; tarayıcı çıktısı `PAGE_CLEARED` olur (sayfa yeniden
    açılır); okuma aracının sonucu özgün başvuruyu gösterir (iç içe başvuru yok). Yer tutucusu özgününden kısa olmayan
    ileti (kısa çıktı) kesilmez, sonraki eskiye geçilir."""
    last_ai = max((i for i, m in enumerate(messages) if isinstance(m, AIMessage)), default=-1)
    tools = [i for i, m in enumerate(messages) if isinstance(m, ToolMessage)]
    calls = tool_calls(messages)
    out, count, total = list(messages), 0, TOKEN_COUNTER(messages)
    target = total - ceil((total - budget) / step) * step if step > 0 and total > budget else budget
    earlier, last_turn = [i for i in tools if i < last_ai], [i for i in tools if i > last_ai][:-1]
    for positions, goal in ((earlier, target), (last_turn, budget)):
        for i in positions:
            if total <= goal:
                break
            message = cast(ToolMessage, out[i])
            if message.response_metadata.get("context_editing", {}).get("cleared"):
                continue
            short = cast(M, message.model_copy(update={"content": _placeholder(message, calls)}))
            saved = TOKEN_COUNTER([message]) - TOKEN_COUNTER([short])
            if saved <= 0:              # yer tutucu özgünden kısa değil ("ok", kısa hata): kesmek bağlamı büyütür
                continue
            out[i], total, count = short, total - saved, count + 1
    return out, count


def _placeholder(message: ToolMessage, calls: dict[str, tuple[str, dict[str, Any]]]) -> str:
    name, chars = tool_name(message, calls), len(str(message.text))
    if name in BROWSER_TOOLS:
        return PAGE_CLEARED
    if name == READ_TOOL_RESULT:
        ref = str(calls.get(message.tool_call_id, ("", {}))[1].get("ref") or "").strip()
        original = calls.get(ref)
        return compacted(ref, original[0] if original else READ_TOOL_RESULT, chars)
    return compacted(message.tool_call_id, name, chars)
