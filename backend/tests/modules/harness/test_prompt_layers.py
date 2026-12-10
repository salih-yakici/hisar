"""H1 (docs/19 §3.1, §3.3): katmanlı talimat, harness dosyası, araç sonucu sözleşmesi, adım şeffaflığı."""
import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from modules.harness.adapters.catalog_files import load_harness, load_mcp_hints
from modules.harness.domain import tool_result
from modules.harness.domain.prompt import (
    Connection,
    HarnessPrompt,
    PromptEnvironment,
    clock_text,
    compose,
    parse_harness,
    time_note,
)

CATALOG = Path(__file__).resolve().parents[4] / "catalog"


def test_sections_in_fixed_order_with_precedence():
    env = PromptEnvironment(date(2026, 10, 10), "portal", (Connection("Atlassian Cloud", "Site: x.atlassian.net"),),
                      write_tools=("createJiraIssue",), timezone="Europe/Berlin")
    text = compose(HarnessPrompt(1, "KURALLAR"), "Resmi dil.", "Sen Jira asistanısın.", env)
    order = [text.index(h) for h in ("# Platform kuralları", "# Kurum talimatı", "# Asistanın görevi", "# Ortam")]
    assert order == sorted(order)
    assert "- Bugün: 10 Ekim 2026, Cumartesi (2026-10-10). Saat dilimi: Europe/Berlin." in text   # kurumun (DZ3 A5) and "- Kanal: kurum portalı sohbeti." in text
    assert "- Atlassian Cloud bağlantı bilgisi: Site: x.atlassian.net" in text
    assert "- Onaylı yazma araçları: createJiraIssue" in text
    bare = compose(None, "  ", "Görev.", PromptEnvironment(date(2026, 1, 1), "api"))
    assert bare.startswith("# Asistanın görevi\nGörev.") and "# Kurum talimatı" not in bare   # boş katman yok


def test_skills_index_comes_before_environment():
    """BG adım 5: asistan başına sabit Skill dizini değişken Ortam'dan önce (önek önbelleği); dört bölümün sırası
    aynı, Ortam en sonda."""
    text = compose(HarnessPrompt(1, "KURALLAR"), "Resmi dil.", "Görev.", PromptEnvironment(date(2026, 1, 1), "portal"),
                   (("jql-writing", "JQL yazımı", "Jira araması için JQL kuralları."),))
    heads = ("# Platform kuralları", "# Kurum talimatı", "# Asistanın görevi", "# Skill'ler", "# Ortam")
    order = [text.index(h) for h in heads]
    assert order == sorted(order) and text.rindex("\n# ") == text.index("# Ortam") - 1


def test_upcoming_days_cross_year_with_correct_weekdays():
    text = compose(None, "", "x", PromptEnvironment(date(2026, 12, 30), "portal"))
    assert "- Bugün: 30 Aralık 2026, Çarşamba" in text
    assert "Önümüzdeki günler: 31 Aralık Perşembe (yarın), 1 Ocak Cuma, 2 Ocak Cumartesi," in text
    assert "6 Ocak Çarşamba." in text


def test_clock_text_names_day_month_weekday_minute_and_zone():
    """`current_time` sonucu (KSD2 K4): kurumun saatiyle; yıl geçişi dahil."""
    assert clock_text(datetime(2026, 11, 2, 9, 5, tzinfo=UTC), "Europe/Istanbul") == \
        "Şu an: 2 Kasım 2026 Pazartesi, 09:05 (Europe/Istanbul)."
    assert clock_text(datetime(2027, 1, 1, 0, 0, tzinfo=UTC), "Asia/Tokyo") == "Şu an: 1 Ocak 2027 Cuma, 00:00 (Asia/Tokyo)."


def test_time_note_names_day_and_minute():
    assert time_note(datetime(2026, 11, 2, 9, 5, tzinfo=UTC)).endswith("Şu an: 2 Kasım 2026 Pazartesi, 09:05.")


def test_channel_limits_and_unreachable_are_environment_facts():
    text = compose(None, "", "x", PromptEnvironment(date(2026, 1, 1), "embed", write_blocked=True, unreachable=True))
    assert "Kanal: gömülü pencere" in text
    assert "yalnızca kurum portalının Sohbet ekranında" in text and "şu an ulaşılamıyor" in text
    assert "erişim izinleri" not in text
    blocked = compose(None, "", "x", PromptEnvironment(date(2026, 1, 1), "portal", access_blocked=True))
    assert "erişim izinleri nedeniyle bu kullanıcıya açık değil" in blocked and "ulaşılamıyor" not in blocked


def test_harness_file_is_versioned_and_loaded():
    harness = load_harness(CATALOG / "harness" / "system.md")
    assert harness.version >= 1 and "[sonuç: boş]" in harness.text and "Asistanın görevi" in harness.text
    with pytest.raises(ValueError):
        parse_harness("sürümsüz metin")


@pytest.mark.parametrize("text,status,count", [
    (json.dumps({"data": {"isLast": True, "issues": []}}), "empty", 0),
    (json.dumps({"data": {"issues": [{"key": "SCRUM-1"}, {"key": "SCRUM-2"}]}}), "ok", 2),
    (json.dumps({"data": {"resources": []}}), "empty", 0),
    (json.dumps([1, 2, 3]), "ok", 3),
    (json.dumps({"name": "x"}), "ok", None),          # tanınmayan yapı: "boş" denmez
    ("Sonuç yok.", "empty", 0),
    ("   ", "empty", 0),
    ("{bozuk", "ok", None),
    ("düz metin cevap", "ok", None),
])
def test_empty_detection_is_conservative(text, status, count):
    outcome = tool_result.classify(text)
    assert (outcome.status, outcome.count) == (status, count)


def test_render_labels_and_hint_only_when_useful():
    assert tool_result.render(tool_result.ToolOutcome("empty", 0), "{}", "statusCategory kullan").splitlines() == [
        "[sonuç: boş]", "{}", "İpucu: statusCategory kullan"]
    assert tool_result.render(tool_result.ToolOutcome("ok", 4), "x", "ipucu").splitlines() == ["[sonuç: 4 kayıt]", "x"]
    assert tool_result.render(tool_result.classify("", failed=True), "Araç başarısız: 401").startswith("[hata]")


def test_catalog_card_hints_loaded():
    hints = load_mcp_hints(CATALOG / "mcp" / "catalog.yaml")
    assert "statusCategory" in hints["atlassian-cloud"]["empty"]
