"""HS adım 4b: ajan yapılandırma şeması — alan türleri, doğrulama (Pydantic), JSON Schema (LangGraph context_schema
yaklaşımı), kiracıdaki kayıtlarla denetim. Kiracı denetimi sözleşme sahteleriyle (ANAYASA §9)."""
import uuid

import pytest

from hisar_core.errors import AppError
from modules.harness.adapters.pydantic_context_validator import FIELD_BUILDERS, json_schema, validate_context
from modules.harness.contract import FIELD_TYPES, ConfigField, ConfigSchema
from tests.contracts.connections.fakes import FakeToolCatalog, _Connection
from tests.contracts.knowledge.fakes import FakeLibrary, _Collection

T, OTHER = uuid.uuid4(), uuid.uuid4()
COL, FOREIGN = uuid.uuid4(), uuid.uuid4()
SCHEMA = ConfigSchema((
    ConfigField("site", "text", "Site adı", required=True, max_length=20),
    ConfigField("limit", "number", "Tutar sınırı", minimum=0, maximum=1000, default=100),
    ConfigField("onay", "boolean", "Onay iste", default=True),
    ConfigField("dil", "select", "Dil", options=("tr", "en"), default="tr"),
    ConfigField("arsiv", "collection", "Arşiv koleksiyonu"),
    ConfigField("erp", "connection", "ERP bağlantısı"),
))


@pytest.fixture
def lookups():
    library, tools = FakeLibrary(), FakeToolCatalog()
    library.collections = {COL: _Collection(T, "arsiv"), FOREIGN: _Collection(OTHER, "yabanci")}
    tools.connections[(T, "erp")] = _Connection("ERP", "h_erp")
    tools.connections[(T, "bekleyen")] = _Connection("Bekleyen", "h_b", approved=False)
    return library, tools


def test_every_field_type_has_a_builder():
    assert set(FIELD_BUILDERS) == set(FIELD_TYPES)


def test_schema_definitions_reject_bad_shapes():
    for bad in (lambda: ConfigField("x", "renk", "X"), lambda: ConfigField("bir alan", "text", "X"),
                lambda: ConfigField("d", "select", "D"),
                lambda: ConfigSchema((ConfigField("a", "text", "A"), ConfigField("a", "number", "A")))):
        with pytest.raises(ValueError):
            bad()


def test_json_schema_is_standard_with_reference_markers():
    js = json_schema(SCHEMA)
    assert js["type"] == "object" and js["required"] == ["site"] and js["additionalProperties"] is False
    props = js["properties"]
    assert props["site"]["title"] == "Site adı" and props["dil"]["anyOf"][0]["enum"] == ["tr", "en"]
    assert props["limit"]["default"] == 100
    assert props["arsiv"]["x-hisar-ref"] == "collection" and props["erp"]["x-hisar-ref"] == "connection"


async def test_valid_values_are_normalised(lookups):
    clean = await validate_context(T, SCHEMA, {"site": "Merkez", "arsiv": str(COL), "erp": "erp"}, *lookups)
    assert clean == {"site": "Merkez", "limit": 100, "onay": True, "dil": "tr", "arsiv": COL, "erp": "erp"}


@pytest.mark.parametrize("values, fields", [
    ({}, ["site"]),                                                           # zorunlu
    ({"site": "x" * 21}, ["site"]),                                           # uzunluk
    ({"site": "a", "limit": 5000, "dil": "de"}, ["dil", "limit"]),            # aralık, seçenek
    ({"site": "a", "bilinmeyen": 1}, ["bilinmeyen"]),                         # şemada olmayan anahtar
    ({"site": "a", "arsiv": str(FOREIGN)}, ["arsiv"]),                        # başka kiracının koleksiyonu
    ({"site": "a", "arsiv": str(uuid.uuid4())}, ["arsiv"]),
    ({"site": "a", "erp": "bekleyen"}, ["erp"]),                              # onaysız bağlantı
])
async def test_invalid_values_name_fields_without_values(lookups, values, fields):
    with pytest.raises(AppError) as e:
        await validate_context(T, SCHEMA, values, *lookups)
    assert e.value.code == "config_invalid" and e.value.status == 422
    assert [d["field"] for d in e.value.details] == fields
    assert all(set(d) == {"field", "issue"} for d in e.value.details)          # değer geri yansımaz
