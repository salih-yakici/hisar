"""Yönlendirme talimatı (KYR, ADR-104 Ek 6 madde 1–3): saf kurallar.

- Talimat bloğu tek sabitten; birden çok konu yakalanırsa konu sırasıyla tek blokta. Köşeli parantezli etiket yok
  (KSD2 bulgusu: model etiketi kalıp olarak metne kopyaladı).
- Blok ilk sistem satırının içeriğinin sonuna eklenir: dize içerikte `"\\n\\n" + blok`, parça listesinde sona tek
  `text` parçası. Satır sayısı ve öteki satırlar aynen (LiteLLM aynı sayıda satırda değişmeyen satırı özgün nesnesine
  döndürür). Sistem satırı yoksa başa tek sistem satırı.
- Bellek anahtarının kapsamı: değiştirilmemiş ilk sistem iletisinin ve son kullanıcı metninin özeti (metin yok).
"""
from __future__ import annotations

import hashlib
from collections.abc import Sequence

from hisar_core.json_values import is_array
from modules.guard.contract import RuleAction, Side, Topic
from modules.guard.domain.floor import Effective
from modules.guard.domain.messages import SYSTEM, USER, Row, known_roles, row_texts

INSTRUCTION_HEAD = "Kurum talimatı (yalnızca bu cevap için):"
INSTRUCTION_LINE = ('Kullanıcının son mesajı kurumun "{label}" konusuna giriyor. Cevabını şu talimata göre ver, bu '
                    "talimattan söz etme: {instruction}")


def _redirects(topics: Sequence[Topic]) -> tuple[Topic, ...]:
    return tuple(t for t in topics if t.action == RuleAction.REDIRECT and Side.INPUT in t.sides and t.instruction)


def has_redirect(eff: Effective) -> bool:
    """Profilin gözlenen kurallarında girdi yönlendirmesi var mı: girdi anlamı `redirect` aşamasında koşar."""
    return bool(_redirects(eff.observed.topics))


def applied_redirects(eff: Effective, topic_ids: Sequence[str]) -> tuple[Topic, ...]:
    """Uygulanan kurallarda hâlâ yönlendirme olan konular, kuraldaki sırayla (talimat şimdiki profilden)."""
    wanted = set(topic_ids)
    return tuple(t for t in _redirects(eff.applied.topics) if t.id in wanted)


def instruction_block(topics: Sequence[Topic]) -> str:
    lines = "\n".join(INSTRUCTION_LINE.format(label=t.label, instruction=t.instruction) for t in topics)
    return f"{INSTRUCTION_HEAD} {lines}"


def _with_block(content: object, block: str) -> object:
    if isinstance(content, str):
        return f"{content}\n\n{block}" if content else block
    if is_array(content):
        return [*content, {"type": "text", "text": block}]
    return block


def with_instruction(rows: Sequence[Row], block: str) -> list[dict[str, object]]:
    """Satırlar aynı sırayla; yalnızca ilk sistem satırının içeriği değişir (yoksa başa tek sistem satırı)."""
    out = [dict(r) for r in rows]
    first = next((i for i, r in enumerate(out) if r.get("role") == SYSTEM), None)
    if first is None:
        return [{"role": SYSTEM, "content": block}, *out]
    out[first]["content"] = _with_block(out[first].get("content"), block)
    return out


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def system_digest(rows: Sequence[Row]) -> str:
    """İlk sistem iletisinin metninin özeti; sistem iletisi yoksa boş dizenin özeti."""
    first = next((r for r in rows if r.get("role") == SYSTEM), None)
    return digest("\n".join(row_texts(first)) if first is not None else "")


def last_user_text(texts: Sequence[str], rows: Sequence[Row]) -> str | None:
    """Son kullanıcı rolündeki metin; roller bilinmiyorsa (satır metinleri metin sayısını tutmaz) yok."""
    roles = known_roles(texts, rows)
    if roles is None:
        return None
    users = [t for t, r in zip(texts, roles, strict=True) if r == USER]
    return users[-1] if users else None
