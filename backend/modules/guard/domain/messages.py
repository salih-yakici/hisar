"""LiteLLM Generic Guardrail API isteğindeki iletiler (KS › Geçit akışı; LiteLLM 1.103.4
`llms/openai/chat/guardrail_translation/handler.py`):

- `texts` kapsamdaki iletilerin (sistem iletisi hariç, `skip_system_message_in_guardrail`) metinleri, ileti sırasıyla:
  dize içerik bir metin, liste içerikte her `text` öğesi bir metin. `structured_messages` aynı kapsamdaki satırlar;
  metnin hangi rolden geldiği (araç sonucu → `scan_documents`) satırlardan çıkarılır. Sayı tutmazsa rol bilinmez:
  bütün metinler kullanıcı metni sayılır (hepsi denetlenir).
- Geçmiş asistan iletisindeki araç argümanı yalnızca satır geri yazımıyla maskelenebilir (yanıtta `tool_calls` yok).
  Satır geri yazılınca LiteLLM `texts`'i yok sayar: satırın içerik metinleri de maskelenir; `content: null` korunur.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from hisar_core.json_values import as_array, as_object, is_array, is_object

Row = Mapping[str, object]
USER, TOOL = "user", "tool"


def _row_texts(row: Row) -> list[str]:
    content = row.get("content")
    if isinstance(content, str):
        return [content]
    return [str(item["text"]) for item in as_array(content) if is_object(item) and item.get("text") is not None]


def text_roles(texts: Sequence[str], rows: Sequence[Row] | None) -> tuple[str, ...]:
    """Her metnin rolü; satırlarla eşleşmezse hepsi kullanıcı (bilinmeyen rol taranmadan geçmesin)."""
    roles = [str(row.get("role") or USER) for row in rows or () for _ in _row_texts(row)]
    return tuple(roles) if len(roles) == len(texts) else (USER,) * len(texts)


def ends_with_user(rows: Sequence[Row] | None, roles: Sequence[str]) -> bool:
    """İstek kullanıcı iletisiyle mi bitiyor (bugünkü `hisar_guard` kuralı: ajan döngüsünün ara turları yargıca
    gitmez)."""
    if rows:
        return str(rows[-1].get("role") or "") == USER
    return bool(roles) and roles[-1] == USER


def tool_arguments(calls: Sequence[object]) -> tuple[str, ...]:
    """Araç çağrılarının argüman metinleri (OpenAI biçimi `function.arguments`)."""
    return tuple(str(as_object(as_object(c).get("function")).get("arguments") or "") for c in calls)


def row_arguments(rows: Sequence[Row] | None) -> tuple[str, ...]:
    return tuple(a for row in rows or () for a in tool_arguments(as_array(row.get("tool_calls"))))


def _masked_content(content: object, mask: Callable[[str], str]) -> object:
    if isinstance(content, str):
        return mask(content)
    if not is_array(content):
        return content
    return [{**item, "text": mask(str(item["text"]))} if is_object(item) and item.get("text") is not None else item
            for item in content]


def masked_rows(rows: Sequence[Row], mask_text: Callable[[str, str], str],
                mask_arguments: Callable[[str], str]) -> list[dict[str, object]]:
    """Satırların içerik metinleri (`mask_text(rol, metin)`) ve araç argümanları maskelenmiş kopyası; başka alan
    (`content: null` dahil) aynen."""
    out: list[dict[str, object]] = []
    for row in rows:
        role = str(row.get("role") or USER)
        new: dict[str, object] = dict(row)
        if "content" in row:
            new["content"] = _masked_content(row.get("content"), lambda t, r=role: mask_text(r, t))
        calls = as_array(row.get("tool_calls"))
        if calls:
            new["tool_calls"] = [_masked_call(c, mask_arguments) for c in calls]
        out.append(new)
    return out


def _masked_call(call: object, mask: Callable[[str], str]) -> object:
    if not is_object(call) or not is_object(fn := call.get("function")):
        return call
    return {**call, "function": {**fn, "arguments": mask(str(fn.get("arguments") or ""))}}
