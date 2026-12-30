"""LiteLLM Generic Guardrail API isteğindeki iletiler (KS › Geçit akışı; LiteLLM 1.103.11
`llms/openai/chat/guardrail_translation/handler.py`):

- `texts` kapsamdaki iletilerin (sistem iletisi hariç, `skip_system_message_in_guardrail`) metinleri, ileti sırasıyla:
  dize içerik bir metin, liste içerikte her `text` öğesi bir metin. `structured_messages` aynı kapsamdaki satırlar;
  metnin hangi rolden geldiği (araç sonucu → `scan_documents`) satırlardan çıkarılır. Sayı tutmazsa rol bilinmez:
  bütün metinler kullanıcı metni sayılır (hepsi denetlenir).
- Araç çağrısı argümanı hiçbir yolda maskelenmez (TL kararı F2); geçmiş asistan iletisindeki argüman denetlenmez.
  Cevaptaki argümana yalnızca ENGEL uygulanır: argüman JSON olarak ayrıştırılır, anahtar ve değer yaprakları denetlenir
  (kaçışlı Unicode / tırnakla üretilen değer de yakalanır; sayı kaynaktaki biçimiyle); geçersiz ya da çok derin JSON'da
  ham metin.
"""
from __future__ import annotations

import json
from collections.abc import Mapping, Sequence

from hisar_core.json_values import as_array, as_object, is_object
from modules.guard.contract import GuardInputMode

Row = Mapping[str, object]
USER, TOOL, SYSTEM = "user", "tool", "system"


def row_texts(row: Row) -> list[str]:
    content = row.get("content")
    if isinstance(content, str):
        return [content]
    return [str(item["text"]) for item in as_array(content) if is_object(item) and item.get("text") is not None]


def known_roles(texts: Sequence[str], rows: Sequence[Row] | None) -> tuple[str, ...] | None:
    """Her metnin rolü satırlardan; satır metinleri metin sayısını tutmazsa `None` (roller bilinmez)."""
    roles = [str(row.get("role") or USER) for row in rows or () for _ in row_texts(row)]
    return tuple(roles) if len(roles) == len(texts) else None


def text_roles(texts: Sequence[str], rows: Sequence[Row] | None) -> tuple[str, ...]:
    """Her metnin rolü; satırlarla eşleşmezse hepsi kullanıcı (bilinmeyen rol taranmadan geçmesin)."""
    roles = known_roles(texts, rows)
    return roles if roles is not None else (USER,) * len(texts)


def ends_with_user(rows: Sequence[Row] | None, roles: Sequence[str]) -> bool:
    """İstek kullanıcı iletisiyle mi bitiyor (bugünkü `hisar_guard` kuralı: ajan döngüsünün ara turları yargıca
    gitmez)."""
    if rows:
        return str(rows[-1].get("role") or "") == USER
    return bool(roles) and roles[-1] == USER


def input_text(texts: Sequence[str], rows: Sequence[Row] | None, mode: GuardInputMode | None) -> str | None:
    """Girdi anlamında yargılanacak metin (ADR-104 ek 4). `skip`: yok. `judge`: son kullanıcı rolündeki metin, istek
    araçla bitse de. İddia yoksa ya da `judge`'da roller bilinmiyorsa (satır metinleri metin sayısını tutmaz; rol
    "son kullanıcı metni" güvenilir değil): istek kullanıcı iletisiyle bitiyorsa son metin (bugünkü kural). Sistem
    iletisinin metni hiçbir yolda yargılanmaz (KYR: yönlendirme koruyucusu sistem iletisini de `texts`'te görür): rol
    biliniyorsa son metnin rolü kullanıcı olmalı, bilinmiyorsa son metin sistem satırının metni olmamalı."""
    if mode == GuardInputMode.SKIP or not texts:
        return None
    roles = known_roles(texts, rows)
    if mode == GuardInputMode.JUDGE and roles is not None:
        users = [t for t, r in zip(texts, roles, strict=True) if r == USER]
        return users[-1] if users else None
    if not ends_with_user(rows, roles if roles is not None else (USER,) * len(texts)):
        return None
    if roles is not None:
        return texts[-1] if roles[-1] == USER else None
    system = {t for row in rows or () if row.get("role") == SYSTEM for t in row_texts(row)}
    return None if texts[-1] in system else texts[-1]


def tool_arguments(calls: Sequence[object]) -> tuple[str, ...]:
    """Araç çağrılarının argüman metinleri (OpenAI biçimi `function.arguments`)."""
    return tuple(str(as_object(as_object(c).get("function")).get("arguments") or "") for c in calls)


def argument_text(raw: str) -> str:
    """Denetlenecek argüman metni: geçerli JSON'un anahtar ve değer yaprakları (metin; sayı kaynaktaki biçimiyle),
    satır satır. Geçersiz ya da çözülemeyecek kadar derin JSON'da ham metin."""
    try:
        parsed: object = json.loads(raw, parse_int=str, parse_float=str, parse_constant=str)
        leaves: list[str] = []
        _leaves(parsed, leaves)
    except (ValueError, RecursionError):
        return raw
    return "\n".join(leaves)


def _leaves(value: object, out: list[str]) -> None:
    if isinstance(value, str):
        out.append(value)
    elif is_object(value):
        for k, v in as_object(value).items():
            out.append(k)
            _leaves(v, out)
    else:
        for v in as_array(value):
            _leaves(v, out)
