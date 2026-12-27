"""Akışta cümle bölme ve bekletme (KS, T5; risk 4)."""
import pytest

from modules.guard.domain.segments import (
    JUDGE_MAX_CHARS,
    SEGMENT_MAX_CHARS,
    complete_length,
    extends,
    holdback,
    judge_context,
    judge_excerpt,
    judge_windows,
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
    assert holdback(text) == 10                                                      # boşluk yoksa pencere sonunda


def test_long_tail_cut_retreats_to_last_space_and_never_splits_a_match():
    """KS inceleme madde 7: zorunlu kesim yarım varlık göndermez — son boşluğa çekilir; eşleşme ya da maske etiketi
    kesimi aşıyorsa kesim eşleşmenin başına (eşleşme kuyruğun başındaysa sonuna)."""
    head = "kelime " * 56                                                            # 392 karakter, noktalamasız
    half = head + "1000000014"                                                       # TCKN'nin ilk 10 hanesi
    assert complete_length(half) == len(head)                                        # yarım sayı bekletilir
    phone = head + "0532 123 45 67 ve devam"                                         # eşleşme 400. karakteri aşıyor
    start = phone.index("0532")
    assert complete_length(phone, [(start, start + len("0532 123 45 67"))]) == start
    tagged = "x" * 395 + "[TCKN_REDACTED] sonra"                                       # boşluksuz pencere, etiket bölünmez
    assert complete_length(tagged) == 395
    crossing = "y" * 10 + "z" * 500
    assert complete_length(crossing, [(5, 450)]) == 450                              # baştaki eşleşme bütün gider


def test_new_sentences_and_context():
    text = "Önceki cümle. Yeni cümle geldi. Yarım"
    judged = len("Önceki cümle. ")
    assert new_sentences(text, judged) == "Yeni cümle geldi."
    assert new_sentences(text, complete_length(text)) == ""
    assert judge_context(text, judged) == "Önceki cümle. "


def test_forward_extension_rule():
    """Gönderilmiş önek yalnızca uzatılabilir; yarım sayı gönderilseydi tamamlanan sayının maskesi öneki değiştirirdi
    (uzatmaz). Kesim yarım sayıyı bekletir: gönderilen önek sayıdan önce biter, maske onu uzatır."""
    assert extends("Birinci cümle. ", "Birinci cümle. İkinci [TCKN_REDACTED].")
    assert not extends("Birinci cümle 1000", "Birinci cümle [TCKN_REDACTED]")
    head = "kelime " * 56
    sent = head[:complete_length(head + "1000000014")]
    assert extends(sent, head + "[TCKN_REDACTED] devam")


def test_judge_excerpt_keeps_head_and_tail_within_the_limit():
    assert judge_excerpt("kısa", 10) == "kısa"
    cut = judge_excerpt("BAS" + "x" * 50 + "SON", 11)
    assert cut == "BASxx…xxSON" and len(cut) == 11


@pytest.mark.parametrize(("length", "count"), [(0, 1), (6000, 1), (6001, 2), (10_700, 2), (10_701, 3), (20_000, 4)])
def test_judge_windows_cover_every_character(length, count):
    """PPY: pencereler metnin her karakterini kapsar, komşular en az 1.300 karakter örtüşür (bu uzunluğa kadar her
    parça bir pencerede bütün görünür), hiçbiri yargıç sınırını aşmaz."""
    text = "".join(chr(0x4E00 + i) for i in range(length))              # her karakter tek: konum bulunabilir
    windows = judge_windows(text)
    assert len(windows) == count and all(len(w) <= JUDGE_MAX_CHARS for w in windows)
    if count == 1:
        assert windows == (text,)
        return
    starts = [text.index(w) for w in windows]
    assert starts[0] == 0 and starts[-1] + len(windows[-1]) == length
    assert all(b - a <= JUDGE_MAX_CHARS - 1300 for a, b in zip(starts, starts[1:], strict=False))
