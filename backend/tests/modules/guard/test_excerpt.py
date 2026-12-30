"""Koşu ayrıntısına yazılacak metnin kesilmesi ve gizlenmesi (KAY Ş1, Ş2, K6): kesim ham metinde, hiçbir konumda yarım
değer kalmaz; sır ve kişisel veri aralıkları birbirini parçalamaz."""
import pytest

from modules.guard.contract import CUT_PADDING, CustomRule, EntityRule, ExcerptState, Rules, masked_excerpt
from modules.guard.domain.floor import storage_rules
from tests.core.pair_samples import OPEN, SAMPLES
from tests.modules.guard.support import PACK

IBAN = "TR33 0006 1005 1978 6457 8413 26"
CARD = "4111 1111 1111 1111"
PHONE = "0532 123 45 67"
TCKN = "10000000146"
MAIL = "ayse.yilmaz@ornek.com.tr"
RULES = storage_rules(None, Rules(entities={}, custom=()), PACK)
VALUES = (IBAN, CARD, PHONE, TCKN, MAIL)


def _cut(text: str, limit: int, rules: Rules = RULES):
    return masked_excerpt(rules, PACK, text, limit)


def _whole(text: str, rules: Rules = RULES) -> str:
    return _cut(text, len(text), rules).text


@pytest.mark.parametrize("field", ["code", "state", "token", "parola"])
@pytest.mark.parametrize("value", VALUES)
@pytest.mark.parametrize("sep", [": ", "=", '": "'])
def test_secret_and_personal_data_spans_never_split_each_other(field, value, sep):
    out = _whole(f"önce {field}{sep}{value} sonra")
    assert out.startswith(f"önce {field}")
    for part in value.split():
        assert part not in out, out


def test_dsn_password_is_hidden_whole():
    """Parolanın sonu e-posta sanılır: iki aralık birleşir, adresin adı da gizlenir."""
    assert _whole("postgres://u:p!w@ornek.com/db") == "postgres://u:***/db"
    assert _whole("postgres://u:gizli@db:5432/x") == "postgres://u:***@db:5432/x"


MIXED = (f"Müşteri {TCKN}, IBAN {IBAN}; kart {CARD} tel {PHONE} e-posta {MAIL} "
         f'{{"password":"iki kelime, uzun","tel":"{PHONE}"}} token=abc.def-ghi Bearer xyz.123 '
         f"password='abc def; ghi' postgres://u:p!w@ornek.com/db sk-AbCdEf123456 son")


@pytest.mark.parametrize("text", [
    MIXED, " ".join([IBAN] * 6), ",".join([CARD] * 6), f"parola: {MAIL} " * 5,
    '{"a":"' + PHONE + '","b":[1,2],"parola":"x y","c":"' + MAIL + '"}' * 3, 'not password = "açık kalan, uzun değer',
], ids=["karışık", "iban", "kart", "parola", "json", "açık tırnak"])
def test_no_half_value_at_any_position(text):
    """Her sınırda sonuç, bütün metnin gizlenmiş hâlinin başıdır: yarım değer olsaydı oradan ayrılırdı."""
    whole = _whole(text)
    for value in (*VALUES, "iki kelime", "abc.def", "xyz.123", "abc def", "p!w", "AbCdEf", "açık kalan"):
        assert value not in whole
    for limit in range(1, len(text)):
        out = _cut(text, limit)
        assert out.state in (ExcerptState.CUT, ExcerptState.DROPPED)
        assert whole.startswith(out.text), (limit, out.text[-40:])
        assert (out.state is ExcerptState.DROPPED) == (out.text == "")


OTHER = ('{"password":{"a":{"b":"iç, bir"},"c":"iç iki"},"x":1} passphrase="iki kelime" --password uzun-deger '
         "<token>üç dört beş</token> postgres://u:p@rola@db/x?sig=imza%2B1&sp=r env['API_KEY'] = 'altı yedi' son")


def test_no_half_value_in_the_other_formats():
    whole = _whole(OTHER)
    for value in ("iç", "kelime", "uzun-deger", "dört", "rola", "imza", "altı", "yedi"):
        assert value not in whole
    for limit in range(1, len(OTHER)):
        assert whole.startswith(_cut(OTHER, limit).text), limit


@pytest.mark.parametrize("kind", ["PRIVATE KEY", "RSA PRIVATE KEY", "OPENSSH PRIVATE KEY", "ENCRYPTED PRIVATE KEY",
                                  "PGP PRIVATE KEY BLOCK"])
@pytest.mark.parametrize("closed", [True, False])
def test_private_key_is_never_half_shown(kind, closed):
    """Anahtar gövdesi kesim payından (500) uzundur: kapanış pencerede görünmese de hiçbir sınırda parçası kalmaz."""
    body = "\n".join(["MIIEvQIBADANBgkq+/hkiG9w0BAQEFAASC"] * 50)
    end = f"\n-----END {kind}----- sonra gelen metin" if closed else ""
    text = f"anahtar şöyle:\n-----BEGIN {kind}-----\n{body}{end}"
    whole = _whole(text)
    assert whole == "anahtar şöyle:\n***" + (" sonra gelen metin" if closed else "")
    for limit in range(1, min(len(text), 2001)):
        out = _cut(text, limit).text
        assert whole.startswith(out) and "MII" not in out, limit


@pytest.mark.parametrize("text", (SAMPLES | OPEN).values(), ids=SAMPLES | OPEN)
def test_named_pair_is_never_half_shown(text):
    whole = _whole(text)
    assert "GIZLI" not in whole
    for limit in range(1, len(text)):
        assert whole.startswith(_cut(text, limit).text), limit


def test_known_limit_name_outside_the_window():
    """Bilinen sınır (KAY3): değer önce gelir, adı görülen metnin (sınır + pay) dışında kalır. Ad önceyse sınır yok."""
    def text(padding: int) -> str:
        return '{"value":"GIZLI","x":"' + "a " * (padding // 2) + '","name":"password"}'
    assert "GIZLI" in _cut(text(CUT_PADDING + 100), 100).text
    assert "GIZLI" not in _cut(text(CUT_PADDING - 100), 100).text
    far = '{"name":"password","x":"' + "a " * 2000 + '","value":"GIZLI uzun değer"}'
    assert all("GIZLI" not in _cut(far, limit).text for limit in range(len(far) - 30, len(far)))


def test_masking_does_not_pull_later_text_in():
    """K6: maske metni kısaltsa da sınırdan sonraki ham metin girmez (2.500'den 1.221'e inen IBAN'lı örnek)."""
    text = (IBAN + " ") * 65 + "SINIRDAN SONRA"
    out = _cut(text[:2500], 2000)
    assert out.state is ExcerptState.CUT and out.text.count("[IBAN_REDACTED]") == 2000 // len(IBAN + " ")
    long = "satır " * 200 + f"{MAIL} " * 150
    assert "@" not in _cut(long, 2000).text and "ayse" not in _cut(long, 2000).text


def test_consecutive_ibans_and_tight_json_do_not_vanish():
    assert len(_cut(" ".join([IBAN] * 100), 2000).text) > 900
    tight = '{"rows":[' + ",".join(f'{{"id":{i},"ad":"kayit{i}"}}' for i in range(300)) + "]}"
    out = _cut(tight, 2000)
    assert out.state is ExcerptState.CUT and 1950 < len(out.text) <= 2000 and tight.startswith(out.text)


def test_no_safe_point_drops_the_text():
    assert _cut("a" * 3000, 2000) == _cut("9" * 3000, 2000)
    assert _cut("a" * 3000, 2000).state is ExcerptState.DROPPED
    assert _cut('"x' * 1500, 2000).text == ""


def test_short_and_empty_text_is_not_cut():
    assert _cut("kısa metin", 10).state is ExcerptState.FULL
    assert (_cut("", 10).text, _cut("", 10).state) == ("", ExcerptState.FULL)


def test_custom_rules_apply_and_are_not_split():
    rules = storage_rules(Rules(entities={"tckn": EntityRule(False, "MASK")},
                                custom=(CustomRule("keyword", "Gizli", "kartal projesi", "BLOCK"),)),
                          Rules(entities={}, custom=()), PACK)
    text = f"rapor kartal projesi {TCKN} bitti"
    whole = _whole(text, rules)
    assert "kartal" not in whole and TCKN not in whole
    for limit in range(1, len(text)):
        assert whole.startswith(_cut(text, limit, rules).text)
