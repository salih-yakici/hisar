"""ChartSpec sürüm 1 (SM adım 4): ortak örnek kümesi, sayı denetimi ve formül enjeksiyonu (security koşul 1)."""
import math

import pytest
from pydantic import ValidationError

from modules.docgen.contract import CategoryChart, ChartType, DeckError, NumberFormat, Series, Table
from modules.docgen.domain.chart import check_chart
from modules.docgen.domain.parts import check_table
from modules.docgen.domain.text import FORMULA_LEADS
from tests.modules.docgen.support import COLUMN, SAMPLES, chart

INVALID = SAMPLES["invalid"]


@pytest.mark.parametrize("sample", SAMPLES["valid"], ids=lambda s: s["name"])
def test_valid_samples_pass_schema_and_domain(sample):
    check_chart("chart", chart(sample["spec"]))


@pytest.mark.parametrize("sample", [s for s in INVALID if s["stage"] == "schema"], ids=lambda s: s["name"])
def test_structural_samples_rejected_by_contract_types(sample):
    """Taşıma katmanı sözleşme tiplerinden katı kipte doğrular: metin / mantıksal değer sayıya çevrilmez."""
    with pytest.raises(ValidationError):
        chart(sample["spec"])


@pytest.mark.parametrize("sample", [s for s in INVALID if s["stage"] == "domain"], ids=lambda s: s["name"])
def test_domain_samples_rejected_with_path(sample):
    spec = chart(sample["spec"])
    with pytest.raises(DeckError) as caught:
        check_chart("chart", spec)
    assert caught.value.path == sample["path"]


def test_sample_set_covers_every_type_and_number_format():
    valid = [s["spec"] for s in SAMPLES["valid"]]
    assert {s.get("number_format", "number") for s in valid} | {NumberFormat.NUMBER} >= {
        NumberFormat.DECIMAL, NumberFormat.PERCENT, NumberFormat.INTEGER, NumberFormat.CURRENCY_TRY}
    assert {s["type"] for s in valid} <= set(ChartType)
    assert ChartType.SCATTER in {s["type"] for s in valid}


@pytest.mark.parametrize("lead", FORMULA_LEADS)
@pytest.mark.parametrize("field", ["category", "series", "title", "unit"])
def test_formula_lead_rejected_in_workbook_text(lead, field):
    """`=1+1` gibi metin gömülü Excel'de formül olurdu (XlsxWriter `strings_to_formulas`); reddedilir, içerik iletide
    yok."""
    text = f"{lead}1+1"
    spec = {**COLUMN, "categories": ["Ç1", "Ç2"]}
    if field == "category":
        spec["categories"] = ["Ç1", text]
    elif field == "series":
        spec["series"] = [{"name": text, "values": [1, 2]}]
    else:
        spec[field] = text
    with pytest.raises(DeckError) as caught:
        check_chart("chart", chart(spec))
    assert "formül" in caught.value.reason
    assert "1+1" not in str(caught.value)


@pytest.mark.parametrize("cell", ["=HYPERLINK(\"http://x\")", "+1", "-2+3", "@A1", "\t=1", "\r=1"])
def test_formula_lead_rejected_in_table_cells(cell):
    with pytest.raises(DeckError) as caught:
        check_table("table", Table(header=("Ad", "Değer"), rows=(("Ege", cell),)))
    assert caught.value.path == "table.rows[0][1]"
    with pytest.raises(DeckError) as caught:
        check_table("table", Table(header=("Ad", cell), rows=(("Ege", "1"),)))
    assert caught.value.path == "table.header[1]"


def test_formula_like_text_inside_is_allowed():
    check_chart("chart", chart({**COLUMN, "categories": ["Gelir = satış", "Kâr - gider"]}))


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_non_finite_values_rejected(value):
    spec = chart({**COLUMN, "series": [{"name": "Gelir", "values": [1, value]}]})     # JSON NaN / Infinity
    with pytest.raises(DeckError) as caught:
        check_chart("chart", spec)
    assert caught.value.path == "chart.series[0].values[1]"


@pytest.mark.parametrize("value", ["3", True, None])
def test_non_numbers_rejected_even_without_transport_validation(value):
    """Taşıma dışından kurulan değer de (sözleşme tipine aykırı) domain'de reddedilir."""
    spec = CategoryChart(schema_version=1, type=ChartType.COLUMN, categories=("A",),
                         series=(Series(name="X", values=(value,)),))
    with pytest.raises(DeckError, match="sayı"):
        check_chart("chart", spec)
