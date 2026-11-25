"""Toplu iş kuralları (SES S5): taslak temizliği, gece penceresi (gece yarısını geçen, bütün gün), analiz şeması
(katı), istem (soru listesi, kesme, talimat değil veri), modelin yanıtının yorumu."""
from datetime import UTC, datetime

import pytest

from hisar_core.errors import AppError
from modules.voice.contract import SENTIMENTS, BatchDraft, Sentiment
from modules.voice.domain.batches import (
    SYSTEM,
    analysis_prompt,
    analysis_schema,
    clean_draft,
    parse_analysis,
    window_start,
)


def test_clean_draft_trims_and_validates():
    d = clean_draft(BatchDraft("  Ekim   çağrıları ", "tr", (" İptal  istedi mi? ", "", "Şikâyet var mı?")))
    assert (d.name, d.questions) == ("Ekim çağrıları", ("İptal istedi mi?", "Şikâyet var mı?"))
    assert clean_draft(BatchDraft("x", None)).language is None
    for bad in (BatchDraft(""), BatchDraft("x", "de"), BatchDraft("x", questions=("a" * 201,))):
        with pytest.raises(AppError):
            clean_draft(bad)


@pytest.mark.parametrize(("utc_hour", "start", "end", "expected_utc_hour"), [
    (9, 22, 6, 19),      # İstanbul 12:00 → bugün 22:00 (UTC 19)
    (20, 22, 6, None),   # İstanbul 23:00 → pencere içinde
    (2, 22, 6, None),    # İstanbul 05:00 → pencere içinde
    (4, 22, 6, 19),      # İstanbul 07:00 → bu akşam 22:00
    (9, 1, 5, 22),       # İstanbul 12:00, pencere 01–05 → yarın 01:00 (UTC 22, bugün)
    (9, 0, 0, None),     # başı = sonu: bütün gün açık
])
def test_window_start(utc_hour, start, end, expected_utc_hour):
    now = datetime(2026, 11, 9, utc_hour, 30, tzinfo=UTC)
    got = window_start(now, start, end, "Europe/Istanbul")
    if expected_utc_hour is None:
        assert got is None
    else:
        assert got > now and got.astimezone(UTC).hour == expected_utc_hour and got.minute == 0


def test_window_follows_the_tenant_timezone():
    """DZ3 A5: pencere kurumun saatiyle; UTC 09:30 Londra'da 09:30 (pencere 22–06 dışı), Tokyo'da 18:30."""
    now = datetime(2026, 11, 9, 9, 30, tzinfo=UTC)
    assert window_start(now, 22, 6, "Europe/London").astimezone(UTC).hour == 22
    assert window_start(now, 22, 6, "Asia/Tokyo").astimezone(UTC).hour == 13
    assert window_start(now, 18, 6, "Asia/Tokyo") is None


def test_schema_is_strict_and_prompt_marks_transcript_as_data():
    schema = analysis_schema(("Soru",))
    assert schema["additionalProperties"] is False and set(schema["required"]) == set(schema["properties"])
    assert schema["properties"]["sentiment"]["enum"] == list(SENTIMENTS)        # yalnızca yeni değerler (DZ6)
    assert all(f"{v}:" in SYSTEM for v in SENTIMENTS)                             # talimat Türkçe, değerler İngilizce
    prompt, cut = analysis_prompt("a" * 100, ("İptal istedi mi?",), 40)
    assert cut and "1. İptal istedi mi?" in prompt and "<<<\n" + "a" * 40 + "\n>>>" in prompt
    assert "soru yok" in analysis_prompt("kısa", (), 40)[0]


def test_parse_pairs_answers_with_questions_and_rejects_bad_output():
    raw = {"summary": " Özet ", "sentiment": "neutral", "topics": ["a", "a", " ", "b", "c", "d", "e", "f"],
           "answers": [{"question": "farklı yazılmış", "answer": "Evet"}]}
    summary, sentiment, topics, answers = parse_analysis(raw, ("S1", "S2"))
    assert (summary, sentiment, topics) == ("Özet", "neutral", ("a", "b", "c", "d", "e"))
    assert answers == (("S1", "Evet"), ("S2", "Kayıtta geçmiyor"))
    with pytest.raises(AppError, match="invalid_model_output"):
        parse_analysis({**raw, "sentiment": "kızgın"}, ())
    for value in {"olumlu", *(set(Sentiment) - set(SENTIMENTS))}:                 # eski değer modelden kabul edilmez
        with pytest.raises(AppError, match="invalid_model_output"):
            parse_analysis({**raw, "sentiment": str(value)}, ())
