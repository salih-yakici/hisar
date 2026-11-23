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

from langchain_core.messages import BaseMessage, ToolMessage
from langchain_core.messages.utils import count_tokens_approximately

from modules.harness.domain.context import COMPACTED

TOKEN_CHARS = 3                 # karakter / token (Türkçe için temkinli)
TOKEN_COUNTER = partial(count_tokens_approximately, chars_per_token=TOKEN_CHARS, extra_tokens_per_message=4)


def compact_tool_results[M: BaseMessage](messages: Sequence[M], budget: int) -> tuple[list[M], int]:
    """Bütçe aşılırsa en eski araç çıktıları yer tutucuyla değişir (en son araç çıktısı korunur; kaynak
    numaraları ajanın kaynak listesinde kalır). Girdi değişmez. Döner: (iletiler, kısaltılan sayısı)."""
    tool_positions = [i for i, m in enumerate(messages) if isinstance(m, ToolMessage)]
    out, compacted, total = list(messages), 0, TOKEN_COUNTER(messages)
    for i in tool_positions[:-1]:
        if total <= budget:
            break
        if out[i].content == COMPACTED:
            continue
        before = TOKEN_COUNTER([out[i]])
        out[i] = out[i].model_copy(update={"content": COMPACTED})
        total -= before - TOKEN_COUNTER([out[i]])
        compacted += 1
    return out, compacted
