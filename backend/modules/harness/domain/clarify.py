"""Netleştirme (PY, docs/07 › Planla-yürüt › Netleştirme): plandan önce tek seferde en çok üç soru, her birinin önerilen
varsayılanı. Saf.

Soru iletisini kod üretir (`clarify_message`), model yeniden yazmaz; önceki asistan iletisinin netleştirme olup
olmadığını aynı biçimden tanıyan tek fonksiyon `is_clarify`'dır (gidiş-dönüş testli). Geçmiş her kanalda istemcinin
verdiği `role/content` biçiminde gelir; işaret yalnızca "soru sorulsun mu" kararını verir, başka hiçbir durum (varsayım,
beceri, bütçe, onay) geçmişteki iletiden okunmaz (security koşul 11). Sahtelenirse olabilecek tek şey soruların
atlanmasıdır; "devam" yazmakla aynı etki.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from hisar_core.json_values import as_array, is_object
from modules.harness.contract import Channel

CLARIFY_STEP = "clarify"            # dış adım adı (`steps[].tool`, ekleme)
QUESTIONS_MAX = 3
QUESTION_CHARS = 200
HEADER = "Başlamadan önce netleştirmem gereken birkaç nokta var:"
FOOTER = 'Cevaplarını yazabilir ya da önerilenlerle sürmem için "devam" yazabilirsin.'
# Soru sorulmayan kanallar: kullanıcısı olmayan iş (görev) ve kimliksiz API (son kullanıcı bildirilmemiş). Değerlendirme
# ve önizleme sorabilir (`asks_clarify` ölçümü ve OS netleştirme seti cevaptaki soruya bakar)
UNATTENDED = frozenset({Channel.TASK})


@dataclass(frozen=True)
class Question:
    question: str
    default: str


def may_ask(channel: Channel, end_user: str | None) -> bool:
    """Bu kanalda kullanıcıya soru sorulabilir mi (sorulamazsa varsayılanlar kullanılır ve cevapta yazılır)."""
    if channel in UNATTENDED or channel == Channel.VOICE:
        return False
    return not (channel == Channel.API and end_user is None)


def clean_questions(raw: object) -> tuple[Question, ...]:
    """Planlayıcının soruları: soru ve varsayılan ikisi de dolu olanlar, en çok üç, metin kısaltılmış."""
    out: list[Question] = []
    for item in (x for x in as_array(raw) if is_object(x)):
        question = " ".join(str(item.get("question") or "").split())[:QUESTION_CHARS]
        default = " ".join(str(item.get("default") or "").split())[:QUESTION_CHARS]
        if question and default:
            out.append(Question(question, default))
    return tuple(out[:QUESTIONS_MAX])


def clarify_message(questions: Iterable[Question]) -> str:
    """Turu bitiren cevap: sabit başlık, numaralı sorular ve önerilen varsayılanlar, sabit kapanış."""
    lines = [f"{i}. {q.question} (Önerilen: {q.default})" for i, q in enumerate(questions, 1)]
    return "\n".join((HEADER, *lines, FOOTER))


def is_clarify(text: str) -> bool:
    """`clarify_message`'ın ürettiği ileti mi (başlık ve kapanış birlikte)."""
    body = text.strip()
    return body.startswith(HEADER) and body.endswith(FOOTER)


def asked_before(history: Iterable[Mapping[str, Any]]) -> bool:
    """Son kullanıcı iletisinden hemen önceki asistan iletisi netleştirme mi ("bir kez" kuralı; art arda sorulmaz)."""
    previous = [m for m in history if m.get("role") in ("user", "assistant")][:-1]
    last = previous[-1] if previous else None
    return last is not None and last.get("role") == "assistant" and is_clarify(str(last.get("content") or ""))


def step_arguments(questions: Iterable[Question], *, embed: bool) -> dict[str, Any]:
    """`clarify` adımının argümanları; gömülü pencerede sorular adımda gitmez (cevapta görünür, security koşul 8)."""
    return {} if embed else {"questions": [{"question": q.question, "default": q.default} for q in questions]}


def as_assumptions(questions: Iterable[Question]) -> tuple[str, ...]:
    """Sorulamayan kanalda (ya da ikinci kez) soruların varsayılanları varsayım olarak (cevapta ve plan kartında)."""
    return tuple(f"{q.question} → {q.default}" for q in questions)
