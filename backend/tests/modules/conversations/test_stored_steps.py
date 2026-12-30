"""KAY: cevabın konuşmada saklanan adımları — araç başına izin listesi, K1 temizliği, toplam sınır."""
import json

from modules.conversations.contract import ChatStep, retained
from modules.conversations.contract.step_retention import BROWSER, INPUTS_KEPT, TEXT_TOOLS, TITLE_TOOLS
from modules.conversations.domain.stored_steps import steps_to_store
from modules.harness.domain import browser, web_search
from modules.harness.services.code_tools import CODE_TOOLS
from modules.harness.services.toolbox import SCHEMAS

BIG = 100_000


def step(tool, output="SONUÇ", **kw):
    return ChatStep(tool, kw.pop("arguments", {}), True, output=output, message="İLETİ", found_titles=("izin.md",), **kw)


def test_only_listed_tools_keep_their_result():
    kept = {t: (r.output, r.message, r.found_titles) for t in (
        "run_code", "calculate", "mcp:Jira/ara", "search_documents", "get_document", "web_search", "read_tool_result",
        "sub_task:general", "assistant:ik", f"{BROWSER}browser_snapshot", "read_file", "yeni_arac")
        if (r := retained(step(t)))}
    text, titles, none = ("SONUÇ", "İLETİ", None), (None, None, ("izin.md",)), (None, None, None)
    assert kept == {"run_code": text, "calculate": text, "mcp:Jira/ara": text, "search_documents": titles,
                    "get_document": titles, "web_search": none, "read_tool_result": none, "sub_task:general": none,
                    "assistant:ik": none, f"{BROWSER}browser_snapshot": none, "read_file": none, "yeni_arac": none}


def test_web_search_keeps_only_the_query_and_count_also_inside_a_subtask():
    web = step("web_search", "Başlık https://ornek.com", arguments={"query": "kur", "url": "https://ornek.com"}, count=8)
    [row] = steps_to_store([step("sub_task:general", "https://ornek.com özeti", children=(web,))], BIG)
    assert row["steps"] == [{"tool": "web_search", "arguments": {"query": "kur"}, "ok": True, "count": 8}]
    assert "ornek.com" not in json.dumps(row)


def test_list_names_are_the_harness_names():
    """Ad harness'te değişirse aracın sonucu sessizce saklanmaz ya da saklanır olmasın."""
    assert ({web_search.WEB_SEARCH}, f"mcp:{browser.CONNECTION}/") == (set(INPUTS_KEPT), BROWSER)
    assert {*SCHEMAS, *CODE_TOOLS} >= TEXT_TOOLS | TITLE_TOOLS


def test_unstorable_characters_are_removed_everywhere():
    bad = "a\x00b\ud800c"
    rows = steps_to_store([step("mcp:Jira/ara", bad, arguments={bad: [bad, {"x": bad}]})], BIG)
    assert rows[0]["output"] == "abc" and rows[0]["arguments"] == {"abc": ["abc", {"x": "abc"}]}
    json.dumps(rows, ensure_ascii=False).encode()


def test_non_finite_numbers_become_text_also_when_nested():
    """jsonb NaN ve sonsuzu reddeder; tek değer yüzünden cevabın bütün adımları kaybolmasın."""
    nan, inf = float("nan"), float("inf")
    args = {"a": nan, "b": {"c": [inf, {"d": -inf}]}, "e": 1.5, "f": 3, "g": True}
    rows = steps_to_store([step("sub_task:general", children=(step("mcp:Jira/ara", arguments=args),))], BIG)
    assert rows[0]["steps"][0]["arguments"] == {"a": "NaN", "b": {"c": ["Infinity", {"d": "-Infinity"}]}, "e": 1.5,
                                                "f": 3, "g": True}
    json.dumps(rows, allow_nan=False)


def test_over_the_total_results_go_first_then_inputs_names_stay():
    steps = [step("run_code", "k" * 300, arguments={"code": "c" * 50}),
             step("sub_task:general", children=(step("mcp:Jira/ara", "u" * 900, arguments={"jql": "j" * 50}),))]
    longest = steps_to_store(steps, 800)
    assert longest[0]["output"] == "k" * 300 and longest[1]["steps"][0]["output"] is None      # en uzun önce
    assert longest[1]["steps"][0]["arguments"] == {"jql": "j" * 50}
    bare = steps_to_store(steps, 1)
    assert [r["tool"] for r in (*bare, *bare[1]["steps"])] == ["run_code", "sub_task:general", "mcp:Jira/ara"]
    assert bare[0]["arguments"] == {} and bare[0]["output"] is None


def test_zero_turns_storage_off_and_no_steps_is_none():
    assert steps_to_store([step("run_code")], 0) is None and steps_to_store([], BIG) is None
