"""Türkçe okunuş (ADR-088 eki: kendi kodumuz): sayılar TDK yazımıyla ayrı, ek okunuşa uyar, değişen parçalar özgün
metindeki yeriyle döner. Set 0. aşamanın Türkçe cümleleri (evals/voice/sentences_tr.txt) ve sık biçimler."""
import pytest

from modules.voice.domain.normalize import harmonize, normalize
from modules.voice.domain.numbers_tr import cardinal, number_text, ordinal


@pytest.mark.parametrize("n,spoken", [
    (0, "sıfır"), (10, "on"), (15, "on beş"), (100, "yüz"), (101, "yüz bir"), (1000, "bin"), (1001, "bin bir"),
    (1254, "bin iki yüz elli dört"), (2026, "iki bin yirmi altı"), (101_000, "yüz bir bin"),
    (1_000_000, "bir milyon"), (1_001_000, "bir milyon bin"), (-5, "eksi beş"),
])
def test_cardinal_is_written_apart_without_bir_before_bin_and_yuz(n, spoken):
    assert cardinal(n) == spoken


@pytest.mark.parametrize("n,spoken", [(3, "üçüncü"), (4, "dördüncü"), (14, "on dördüncü"), (40, "kırkıncı"),
                                      (100, "yüzüncü"), (1000, "bininci"), (1250, "bin iki yüz ellinci")])
def test_ordinal(n, spoken):
    assert ordinal(n) == spoken


def test_number_text_with_thousands_and_decimals():
    assert number_text("1.254,15") == "bin iki yüz elli dört virgül on beş"
    assert number_text("3,05") == "üç virgül sıfır beş"


@pytest.mark.parametrize("text,spoken", [
    ("Toplam tutar 1.254,15 TL.", "Toplam tutar bin iki yüz elli dört lira on beş kuruş."),
    ("1,5 TL", "bir lira elli kuruş"), ("₺250", "iki yüz elli lira"), ("$3,99", "üç dolar doksan dokuz sent"),
    ("Randevunuz 14 Kasım 2026, saat 09:30'da.", "Randevunuz on dört Kasım iki bin yirmi altı, saat dokuz otuzda."),
    ("Toplantı 2026-11-05 tarihinde", "Toplantı beş Kasım iki bin yirmi altı tarihinde"),
    ("05.11.2026", "beş Kasım iki bin yirmi altı"),
    ("hafta içi 08.30 ile 17.30 arası", "hafta içi sekiz otuz ile on yedi otuz arası"),
    ("saat 17:05", "saat on yedi sıfır beş"),
    ("%15 indirim", "yüzde on beş indirim"), ("%20'si", "yüzde yirmisi"),
    ("3. kat", "üçüncü kat"), ("1990'lı yıllar", "bin dokuz yüz doksanlı yıllar"),
    ("IP adresi 10.20.30.40", "ay pi adresi on nokta yirmi nokta otuz nokta kırk"),
    ("0532 123 45 67", "sıfır beş yüz otuz iki, yüz yirmi üç, kırk beş, altmış yedi"),
    ("KVKK kapsamında", "ke ve ke ke kapsamında"), ("SGK ve TC", "se ge ke ve te ce"),
    ("NATO toplantısı", "NATO toplantısı"),                                  # ünlülü uzun kısaltma kelime gibi
    ("Qwen3 modeli", "Qwen3 modeli"),                                        # kelimeye bitişik rakam değişmez
    ("Merhaba, nasılsınız?", "Merhaba, nasılsınız?"),
])
def test_normalize(text, spoken):
    assert normalize(text).spoken == spoken


@pytest.mark.parametrize("text,spoken", [
    ("3'te", "üçte"), ("4'te", "dörtte"), ("5'e", "beşe"), ("6'dan", "altıdan"), ("KVKK'ya", "ke ve ke keye"),
    ("SGK'dan", "se ge keden"), ("15 TL'yi", "on beş lirayı"), ("1.254,15 TL'yi", "bin iki yüz elli dört lira on beş "
                                                                                    "kuruşu"),
])
def test_suffix_follows_the_spoken_word(text, spoken):
    assert normalize(text).spoken == spoken


def test_harmonize_drops_the_buffer_after_a_consonant():
    assert harmonize("kuruş", "yi") == "u" and harmonize("lira", "yi") == "yı" and harmonize("üç", "de") == "te"


def test_changes_point_at_the_original_text():
    text = "Tutar 1.254,15 TL, saat 09:30'da."
    result = normalize(text)
    assert [(text[c.start:c.end], c.spoken) for c in result.changes] == [
        ("1.254,15 TL", "bin iki yüz elli dört lira on beş kuruş"), ("09:30'da", "dokuz otuzda")]
    assert all(c.original == text[c.start:c.end] for c in result.changes)
