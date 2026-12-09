"""Akışta cümle bölme ve bekletme (KS, T5; risk 4)."""
from modules.guard.domain.segments import (
    SEGMENT_MAX_CHARS,
    complete_length,
    extends,
    holdback,
    judge_context,
    judge_excerpt,
    new_sentences,
)


def test_sentences_end_at_punctuation_space_newline_or_text_end():
    assert holdback("Birinci cümle burada. İkinci cüm") == len("İkinci cüm")
    assert holdback("Soru mu? Evet! Bitti…") == 0                                    # noktalama metin sonunda
    assert holdback("Satır bir\nsatır iki") == len("satır iki")
    assert complete_length("Dr. Ali geldi") == len("Dr. ")                           # yanlış bölme: daha kısa parça


def test_unpunctuated_last_part_is_held_back():
    text = "Merhaba dünya ve TCKN 10000000146"
    assert holdback(text) == len(text)                                               # LiteLLM son turda gönderir


def test_long_tail_is_cut_at_segment_max():
    text = "a" * (SEGMENT_MAX_CHARS + 10)
    assert holdback(text) == 10


def test_new_sentences_and_context():
    text = "Önceki cümle. Yeni cümle geldi. Yarım"
    judged = len("Önceki cümle. ")
    assert new_sentences(text, judged) == "Yeni cümle geldi."
    assert new_sentences(text, complete_length(text)) == ""
    assert judge_context(text, judged) == "Önceki cümle. "


def test_forward_extension_rule():
    assert extends("Birinci cümle. ", "Birinci cümle. İkinci [TCKN_REDACTED].")
    assert not extends("Birinci cümle 1000", "Birinci cümle [TCKN_REDACTED]")


def test_judge_excerpt_keeps_head_and_tail_within_the_limit():
    assert judge_excerpt("kısa", 10) == "kısa"
    cut = judge_excerpt("BAS" + "x" * 50 + "SON", 11)
    assert cut == "BASxx…xxSON" and len(cut) == 11
