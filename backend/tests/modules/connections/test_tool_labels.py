"""Katalog etiketleri (ADR-023 eki): Türkçe zorunlu, İngilizce isteğe bağlı; bozuk etiket atlanır, gerisi kalır."""
from modules.connections.domain.tool_labels import parse_tool_labels


def test_valid_labels_and_broken_ones_are_skipped_with_reasons():
    catalog = {
        "labels": {"fields": {"summary": {"tr": "Başlık", "en": "Title"}, "bad name!": {"tr": "x"}},
                   "technical": ["cloudId", 3],
                   "browser": {"tools": {"browser_navigate": {"done": {"tr": "Açtı: {{value}}"},
                                                              "act": {"tr": "Açma: {{value}}"}, "arg": "url"}}}},
        "servers": [
            {"slug": "linear", "labels": {"tools": {
                "createIssue": {"done": {"tr": "Kayıt açtı", "en": "Created an issue"}, "act": {"tr": "Kayıt açma"}},
                "noTr": {"done": {"en": "x"}, "act": {"tr": "y"}},
                "noArg": {"done": {"tr": "Açtı: {{value}}"}, "act": {"tr": "Açma"}},
                "tooLong": {"done": {"tr": "x" * 121}, "act": {"tr": "y"}}}}},
            {"slug": "plain"},
        ],
    }
    labels, issues = parse_tool_labels(catalog)
    assert labels["fields"] == {"summary": {"tr": "Başlık", "en": "Title"}} and labels["technical"] == ["cloudId"]
    assert labels["cards"]["browser"]["tools"]["browser_navigate"]["arg"] == "url"
    assert set(labels["cards"]["linear"]["tools"]) == {"createIssue"}
    assert labels["cards"]["linear"]["tools"]["createIssue"]["act"] == {"tr": "Kayıt açma"}     # en yoksa yok
    assert "plain" not in labels["cards"]
    assert len(issues) == 4 and any("noArg" in i for i in issues)


def test_empty_catalog_has_no_labels():
    assert parse_tool_labels({}) == ({"fields": {}, "technical": [], "cards": {}}, [])
