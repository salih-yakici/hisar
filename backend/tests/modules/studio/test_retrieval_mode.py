"""RM adım 1: asistan tanımında doküman araması kipi (`retrieval_mode`). Varsayılan (`always`, bugünkü davranış;
K4) sözlüğe yazılmaz; kayıtlı sürümlerin ve katalog şablonlarının parmak izi değişmez (TA `browser` deseni)."""
from typing import cast

import pytest
import yaml

from hisar_core.config import INFRA_DIR
from hisar_core.errors import AppError
from modules.studio.adapters.catalog_files import load_catalog, load_skills
from modules.studio.contract import DEFAULT_RETRIEVAL_MODE, Definition, RetrievalMode, fingerprint
from modules.studio.domain.template_export import export_template
from modules.studio.domain.template_rules import parse_template

CATALOG = INFRA_DIR.parent / "catalog"
COLLECTION = "00000000-0000-0000-0000-000000000001"
# RM öncesi kaydedilmiş tanım sözlüğü (JSONB biçimi) ve RM öncesi kodun bu girdide verdiği parmak izi
STORED = {"model": "strong", "system_prompt": "Dokümanlardan cevap ver.", "tools": ["search_documents"],
          "temperature": 0.2, "output_format": "markdown", "max_tool_calls": 8, "skills": [], "mcp": [],
          "stream": True, "mcp_write": False, "code_exec": False, "api_write": "off", "api_auto_tools": [],
          "delegates": []}
STORED_FINGERPRINT = "3a70c469f26f042e05b275f4e40192ed05311d2fc378bbb074c4bee1ca7e9f6a"
DOC = Definition("strong", "Dokümanlardan cevap ver.", ("search_documents",))


def test_default_is_always_and_not_written():
    assert DEFAULT_RETRIEVAL_MODE is RetrievalMode.ALWAYS
    assert DOC.retrieval_mode is RetrievalMode.ALWAYS
    assert "retrieval_mode" not in DOC.to_dict()
    assert {m.value for m in RetrievalMode} == {"auto", "always"}


def test_stored_definition_round_trips_with_same_fingerprint():
    d = Definition.from_dict(STORED)
    assert d.retrieval_mode is RetrievalMode.ALWAYS
    assert d.to_dict() == STORED
    assert fingerprint(d, [COLLECTION]) == STORED_FINGERPRINT


def test_explicit_always_is_the_default_and_not_written():
    d = Definition.from_dict({**STORED, "retrieval_mode": "always"}).validated(6)
    assert d.retrieval_mode is RetrievalMode.ALWAYS and "retrieval_mode" not in d.to_dict()
    assert fingerprint(d, [COLLECTION]) == STORED_FINGERPRINT


def test_explicit_mode_round_trips_and_changes_fingerprint():
    d = Definition.from_dict({**STORED, "retrieval_mode": "auto"}).validated(6)
    assert d.retrieval_mode is RetrievalMode.AUTO and d.to_dict()["retrieval_mode"] == "auto"
    assert Definition.from_dict(d.to_dict()) == d
    assert fingerprint(d, [COLLECTION]) != STORED_FINGERPRINT


def test_removed_routed_reads_as_auto_and_is_written_as_auto():
    """AHD (ANAYASA §15.41): saklı `routed` `auto` okunur, `always`'e düşmez; yeniden yazılınca `auto` saklanır. Kipini
    kullanıcının seçtiği yeni tanımda kabul edilmez."""
    d = Definition.from_dict({**STORED, "retrieval_mode": "routed"})
    assert d.retrieval_mode is RetrievalMode.AUTO and d.to_dict()["retrieval_mode"] == "auto"
    assert d == Definition.from_dict({**STORED, "retrieval_mode": "auto"})
    with pytest.raises(AppError) as e:
        Definition("strong", "Talimat", ("search_documents",),
                   retrieval_mode=cast(RetrievalMode, "routed")).validated(6)
    assert (e.value.code, e.value.status) == ("validation_error", 422)


@pytest.mark.parametrize("value", ["gelecek", "", None, 3, ["routed"]])
def test_unknown_stored_value_reads_as_default(value):
    assert Definition.from_dict({**STORED, "retrieval_mode": value}).retrieval_mode is RetrievalMode.ALWAYS


def test_value_outside_the_set_is_rejected():
    bad = Definition("strong", "Talimat", ("search_documents",), retrieval_mode=cast(RetrievalMode, "her-zaman"))
    with pytest.raises(AppError) as e:
        bad.validated(6)
    assert (e.value.code, e.value.status) == ("validation_error", 422)


def test_without_search_documents_mode_falls_back_to_default():
    d = Definition("strong", "Talimat", ("calculate",), retrieval_mode=RetrievalMode.AUTO).validated(6)
    assert d.retrieval_mode is RetrievalMode.ALWAYS and "retrieval_mode" not in d.to_dict()


def test_catalog_document_templates_write_auto_others_no_mode():
    """AKK K3: arama aracı olan (doküman) şablonları `auto` yazar; ötekiler kip yazmaz (anahtarsız = varsayılan)."""
    templates = load_catalog(CATALOG, max_tools=6)
    documents = {slug for slug, t in templates.items() if "search_documents" in t.definition.tools}
    assert {"general-document", "hr-policy", "contract-review", "it-help-desk",
            "vulnerability-impact-analysis"} <= documents
    for slug, t in templates.items():
        raw = yaml.safe_load((CATALOG / f"{slug}.yaml").read_text(encoding="utf-8"))
        if slug in documents:
            assert raw["retrieval_mode"] == "auto", slug
            assert t.definition.retrieval_mode is RetrievalMode.AUTO
            assert t.definition.to_dict()["retrieval_mode"] == "auto", slug
        else:
            assert "retrieval_mode" not in raw, slug
            assert t.definition.retrieval_mode is RetrievalMode.ALWAYS
            assert "retrieval_mode" not in t.definition.to_dict(), slug


def test_template_export_writes_only_non_default():
    skills = frozenset(load_skills(CATALOG / "skills"))
    args = dict(catalog_skills=skills, cards=(), collections=0, groups=0, max_tools=6)
    assert "retrieval_mode" not in export_template("belge", "Belge", "Açıklama", DOC, **args).document
    auto = Definition("strong", "Talimat", ("search_documents",), retrieval_mode=RetrievalMode.AUTO)
    assert export_template("belge", "Belge", "Açıklama", auto, **args).document["retrieval_mode"] == "auto"


def test_parse_template_reads_the_field():
    raw = {"slug": "belge-kip", "name": "Belge", "description": "Açıklama", "model": "strong",
           "tools": ["search_documents"], "system_prompt": "Talimat", "retrieval_mode": "routed"}
    definition = parse_template(raw, max_tools=6, known_skills=set()).definition       # eski şablon dosyası (AHD)
    assert definition.retrieval_mode is RetrievalMode.AUTO and definition.to_dict()["retrieval_mode"] == "auto"


@pytest.mark.parametrize("value", ["rooted", "", None, 3, ["auto"]])
def test_parse_template_rejects_unknown_mode(value):
    """Şablonda yanlış yazılmış kip yükleme hatasıdır; saklı veride bilinmeyen değer varsayılana döner (yukarıda)."""
    raw = {"slug": "belge-kip", "name": "Belge", "description": "Açıklama", "model": "strong",
           "tools": ["search_documents"], "system_prompt": "Talimat", "retrieval_mode": value}
    with pytest.raises(AppError) as e:
        parse_template(raw, max_tools=6, known_skills=set())
    assert (e.value.code, e.value.status) == ("template_invalid", 422)


@pytest.mark.parametrize("value", [m.value for m in RetrievalMode])
def test_parse_template_accepts_known_modes(value):
    raw = {"slug": "belge-kip", "name": "Belge", "description": "Açıklama", "model": "strong",
           "tools": ["search_documents"], "system_prompt": "Talimat", "retrieval_mode": value}
    assert parse_template(raw, max_tools=6, known_skills=set()).definition.retrieval_mode is RetrievalMode(value)
