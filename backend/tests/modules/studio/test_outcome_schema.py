"""Görüşme sonucu şeması (ADR-100, GS adım 1): tanım doğrulaması, asistan tanımına bağlanma (parmak izi değişmez) ve
değer doğrulaması (kural kodda; söylenmeyen `unanswered`, kural dışı `invalid`)."""
from datetime import date

import pytest

from hisar_core.errors import AppError
from modules.studio.contract import (
    Definition,
    FieldType,
    OutcomeField,
    OutcomeSchema,
    OutcomeStatus,
    RecordWhen,
    ValueContext,
    fingerprint,
    validate_value,
    value_schema,
)
from modules.studio.domain.template_export import export_template

CTX = ValueContext(date(2026, 11, 27), "Europe/Istanbul")       # Cuma; saat dilimi testte kurum ayarı yerine


def _schema(*fields: OutcomeField, when: RecordWhen | None = None, enabled: bool = True) -> OutcomeSchema:
    return OutcomeSchema(enabled, "cozum-merkezi-memnuniyet", fields, when)


SURVEY = _schema(
    OutcomeField("anket_onayi", FieldType.CHOICE, "Katılmayı kabul etti mi", {"values": ["evet", "hayir"]}),
    OutcomeField("genel_puan", FieldType.INTEGER, "Genel memnuniyet", {"min": 1, "max": 10}),
    OutcomeField("genel_neden", FieldType.TEXT, "Puanın nedeni", {"max_length": 200}),
    OutcomeField("aranmali", FieldType.BOOLEAN, "Geri aranmalı mı"),
    when=RecordWhen("anket_onayi", "evet"),
)


def test_valid_schema_normalizes_and_round_trips():
    clean = SURVEY.validated()
    assert [f.key for f in clean.fields] == ["anket_onayi", "genel_puan", "genel_neden", "aranmali"]
    assert clean.fields[2].rule == {"max_length": 200}
    assert OutcomeSchema.from_dict(clean.to_dict()) == clean


@pytest.mark.parametrize(("schema", "message"), [
    (_schema(OutcomeField("Genel", FieldType.TEXT)), "alan adı"),
    (_schema(OutcomeField("a", FieldType.TEXT), OutcomeField("a", FieldType.TEXT)), "tekil"),
    (_schema(OutcomeField("p", FieldType.INTEGER, rule={"min": 10, "max": 1})), "en küçük"),
    (_schema(OutcomeField("c", FieldType.CHOICE, rule={"values": ["tek"]})), "seçim alanında"),
    (_schema(*(OutcomeField(f"f{i}", FieldType.BOOLEAN) for i in range(21))), "1–20 alan"),
    (_schema(OutcomeField("m", FieldType.MONEY, rule={"currency": "lira"})), "para birimi"),
    (_schema(OutcomeField("d", FieldType.DATE, rule={"min_days": 5, "max_days": 1})), "tarih aralığında"),
    (_schema(OutcomeField("t", FieldType.DATETIME, rule={"business_hours": ["18:00", "09:00"]})), "mesai"),
    (_schema(OutcomeField("x", FieldType.TEXT), when=RecordWhen("yok", "evet")), "var olmayan alana"),
    (_schema(OutcomeField("x", FieldType.TEXT), when=RecordWhen("x", "evet")), "yalnızca seçim"),
    (_schema(OutcomeField("c", FieldType.CHOICE, rule={"values": ["evet", "hayir"]}),
             when=RecordWhen("c", "belki")), "değeri alana uymuyor"),
    (OutcomeSchema(True, "X Y", (OutcomeField("a", FieldType.TEXT),)), "şema adı"),
])
def test_invalid_schema_is_rejected(schema, message):
    with pytest.raises(AppError) as exc:
        schema.validated()
    assert exc.value.code == "validation_error" and message in exc.value.message


def test_definition_without_outcome_keeps_its_fingerprint():
    base = Definition("strong", "Sen yardımcısın.", ())
    assert "outcome" not in base.to_dict()
    empty = Definition("strong", "Sen yardımcısın.", (), outcome=OutcomeSchema()).validated(max_tools=4)
    assert empty.outcome is None and fingerprint(empty, []) == fingerprint(base, [])


def test_definition_carries_the_validated_schema():
    d = Definition("strong", "Sen anketörsün.", (), outcome=SURVEY).validated(max_tools=4)
    assert d.outcome is not None and d.outcome.enabled
    again = Definition.from_dict(d.to_dict())
    assert again.outcome == d.outcome and fingerprint(again, []) == fingerprint(d, [])
    assert fingerprint(d, []) != fingerprint(Definition("strong", "Sen anketörsün.", ()), [])


def test_template_export_keeps_the_schema():
    d = Definition("strong", "Sen anketörsün.", (), outcome=SURVEY).validated(max_tools=4)
    out = export_template("maxi-anket", "Maxi", "", d, catalog_skills=frozenset(), cards=(), collections=0,
                          groups=0, max_tools=4)
    assert out.document["outcome"]["name"] == "cozum-merkezi-memnuniyet"
    # Şablon yükleyicisi aynı sözlükten geri okur (parse_template → Definition.from_dict)
    from modules.studio.domain.template_rules import parse_template
    back = parse_template({**out.document, "description": "Anket"}, max_tools=4, known_skills=frozenset())
    assert back.definition.outcome == d.outcome


def test_record_when():
    clean = SURVEY.validated()
    assert clean.should_record({"anket_onayi": "evet"}) and not clean.should_record({"anket_onayi": "hayir"})
    assert OutcomeSchema(True, "abc", (OutcomeField("a", FieldType.BOOLEAN),)).validated().should_record({})


@pytest.mark.parametrize(("f", "raw", "value", "status"), [
    (OutcomeField("p", FieldType.INTEGER, rule={"min": 1, "max": 10}), 6, 6, OutcomeStatus.OK),
    (OutcomeField("p", FieldType.INTEGER, rule={"min": 1, "max": 10}), 12, None, OutcomeStatus.INVALID),
    (OutcomeField("p", FieldType.INTEGER, rule={"min": 1, "max": 10}), 8.5, None, OutcomeStatus.INVALID),
    (OutcomeField("p", FieldType.INTEGER), True, None, OutcomeStatus.INVALID),
    (OutcomeField("p", FieldType.INTEGER), None, None, OutcomeStatus.UNANSWERED),
    (OutcomeField("c", FieldType.CHOICE, rule={"values": ["evet", "hayir"]}), "evet", "evet", OutcomeStatus.OK),
    (OutcomeField("c", FieldType.CHOICE, rule={"values": ["evet", "hayir"]}), "belki", None, OutcomeStatus.INVALID),
    (OutcomeField("b", FieldType.BOOLEAN), False, False, OutcomeStatus.OK),
    (OutcomeField("b", FieldType.BOOLEAN), "evet", None, OutcomeStatus.INVALID),
    (OutcomeField("t", FieldType.TEXT, rule={"max_length": 10}), "  kısa   not ", "kısa not", OutcomeStatus.OK),
    (OutcomeField("t", FieldType.TEXT, rule={"max_length": 5}), "çok uzun metin", None, OutcomeStatus.INVALID),
    (OutcomeField("d", FieldType.DATE, rule={"min_days": 0, "max_days": 30}), "2026-12-04", "2026-12-04",
     OutcomeStatus.OK),
    (OutcomeField("d", FieldType.DATE, rule={"min_days": 0, "max_days": 30}), "2026-11-20", None,
     OutcomeStatus.INVALID),
    (OutcomeField("d", FieldType.DATE), "haftaya cuma", None, OutcomeStatus.INVALID),
    (OutcomeField("s", FieldType.DATETIME, rule={"business_hours": ["09:00", "18:00"]}), "2026-11-28T10:30:00",
     "2026-11-28T10:30:00+03:00", OutcomeStatus.OK),
    (OutcomeField("s", FieldType.DATETIME, rule={"business_hours": ["09:00", "18:00"]}), "2026-11-28T21:00:00",
     None, OutcomeStatus.INVALID),
    (OutcomeField("m", FieldType.MONEY, rule={"currency": "TRY", "min": 1}), 1500, 1500, OutcomeStatus.OK),
    (OutcomeField("m", FieldType.MONEY, rule={"currency": "TRY", "min": 1}), 0, None, OutcomeStatus.INVALID),
])
def test_validate_value(f, raw, value, status):
    clean = f.validated()
    out = validate_value(clean, raw, CTX)
    assert (out.value, out.status) == (value, status)
    assert (out.reason is None) == (status != OutcomeStatus.INVALID)


def test_value_schema_is_nullable_and_lists_choices():
    choice = OutcomeField("c", FieldType.CHOICE, rule={"values": ["evet", "hayir"]}).validated()
    assert value_schema(choice) == {"type": ["string", "null"], "enum": ["evet", "hayir", None]}
    assert value_schema(OutcomeField("p", FieldType.INTEGER).validated()) == {"type": ["integer", "null"]}
    assert value_schema(OutcomeField("m", FieldType.MONEY).validated()) == {"type": ["number", "null"]}


@pytest.mark.parametrize(("field", "raw", "rejected", "rule_text"), [
    (OutcomeField("puan", FieldType.INTEGER, rule={"min": 1, "max": 10}), 12345678901, "12345678901",
     "en az 1, en çok 10"),
    (OutcomeField("puan", FieldType.INTEGER, rule={"min": 0}), -7, "7", "en az 0"),
    (OutcomeField("tutar", FieldType.MONEY, rule={"currency": "TRY", "max": 500}), 950.5, "950", "en çok 500"),
    (OutcomeField("gun", FieldType.DATE, rule={"min_days": 0, "max_days": 7}), "1990-04-23", "1990", None),
    (OutcomeField("an", FieldType.DATETIME, rule={"business_hours": ["09:00", "18:00"]}), "2026-11-27T22:10:00+03:00",
     "22:10", "09:00–18:00"),
    (OutcomeField("an", FieldType.DATETIME, rule={"min_days": 0}), "1990-04-23T10:00:00+03:00", "1990", None),
])
def test_invalid_reason_names_the_rule_never_the_rejected_value(field, raw, rejected, rule_text):
    """GS sürüm 7 (security şart 2, ADR-100 md. 3): kural dışı değer kayda geçmez — nedenine de; kesin metin
    sözleşme değil, özellik sabitlenir (yalnızca tanımlı sınır yazılır, "None" yok)."""
    checked = validate_value(field.validated(), raw, CTX)
    assert checked.status == OutcomeStatus.INVALID and checked.value is None
    assert isinstance(checked.reason, str) and checked.reason and rejected not in checked.reason
    assert "None" not in checked.reason
    if rule_text:
        assert rule_text in checked.reason


@pytest.mark.parametrize("raw", [float("inf"), float("-inf"), float("nan")])
@pytest.mark.parametrize("field", [OutcomeField("puan", FieldType.INTEGER, rule={"min": 1, "max": 10}),
                                   OutcomeField("tutar", FieldType.MONEY, rule={"currency": "TRY"})])
def test_non_finite_numbers_are_one_invalid_field_not_a_crash(field, raw):
    """Modelin JSON'u `1e400` / `Infinity` / `NaN` taşıyabilir (`json.loads` kabul eder): alan `invalid`, analiz düşmez
    (Faz 1 hat incelemesi YÜKSEK)."""
    checked = validate_value(field.validated(), raw, CTX)
    assert checked.status == OutcomeStatus.INVALID and checked.value is None
