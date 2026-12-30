"""Zaman çizelgesi (KAY): içeriksiz araç olayı, dosya özeti ve 200 tavanı (`runs.timeline` CHECK'i)."""
from types import SimpleNamespace

from modules.harness.domain.agent import Step
from modules.harness.domain.run_timeline import TIMELINE_MAX, add_code_files, add_files, fit_timeline, tool_event


def file(name, size=10, content_type="application/pdf"):
    return SimpleNamespace(name=name, size=size, content_type=content_type)


def tools(n, inner=0):
    return [{"k": "tool", "id": f"c{i}", "tool": "calculate", "ok": True,
             **({"steps": [{"id": f"c{i}/w{j}", "tool": "x", "ok": True} for j in range(inner)]} if inner else {})}
            for i in range(n)]


def size(events):
    return sum(1 + size(e.get("steps", ())) for e in events)


def test_tool_event_has_no_content():
    child = Step("web_search", {"query": "GİZLİ"}, True, output="GİZLİ", count=8, call_id="c1/w1", ms=30)
    step = Step("sub_task:general", {"task": "GİZLİ"}, False, "timeout", message="GİZLİ", output="GİZLİ",
                found_titles=("GİZLİ.pdf",), children=(child,), call_id="c1", ms=90)
    assert tool_event(step) == {"k": "tool", "id": "c1", "tool": "sub_task:general", "ok": False, "ms": 90,
                                "error": "timeout",
                                "steps": [{"id": "c1/w1", "tool": "web_search", "ok": True, "ms": 30, "count": 8}]}
    assert tool_event(Step("run_code", {"language": "GİZLİ", "code": "GİZLİ"}, True)) == {
        "k": "tool", "tool": "run_code", "ok": True, "language": "python"}


def test_files_are_counted_by_type_and_size_never_by_name():
    event = {"k": "tool", "tool": "create_presentation", "ok": True}
    add_files(event, [file("Ayşe Yılmaz.PDF"), file("x.ayseyilmaz", content_type="application/octet-stream")])
    add_files(event, [file("rapor.xlsx", 5)])
    assert event == {"k": "tool", "tool": "create_presentation", "ok": True, "file_count": 3,
                     "file_types": ["pdf", "xlsx"], "file_bytes": 25}


def test_code_files_go_to_the_last_event_that_ran_code_even_in_a_sub_task():
    ran = {"k": "tool", "tool": "sub_task:general", "ok": True, "steps": [{"tool": "run_code", "ok": True}]}
    events = [{"k": "tool", "tool": "run_code", "ok": True}, ran, {"k": "model"}, *tools(1)]
    add_code_files(events, [file("a.csv")])
    assert ran["file_count"] == 1 and all("file_count" not in e for e in events if e is not ran)
    add_code_files(tools(1), [file("a.csv")])                         # kod çalıştıran olay yok: yazılmaz


def test_timeline_within_the_limit_is_unchanged():
    events = tools(TIMELINE_MAX)
    assert fit_timeline(events) == events


def test_overflow_keeps_approval_limit_and_last_event_and_counts_the_dropped():
    approval, limit = {"k": "approval", "action_id": "a", "tool": "t", "decision": "approve"}, {
        "k": "limit", "tool": "t", "count": 2}
    events = [*tools(150), approval, *tools(100), limit, {"k": "model", "ms": 7}]
    out = fit_timeline(events)
    assert size(out) == TIMELINE_MAX and approval in out and limit in out
    assert out[-1] == {"k": "model", "ms": 7, "dropped": 253 - 200} and out[:150] == events[:150]


def test_inner_steps_count_and_a_huge_last_event_does_not_push_out_the_approval():
    approval = {"k": "approval", "action_id": "a", "tool": "t", "decision": "reject"}
    out = fit_timeline([*tools(3, inner=60), approval, *tools(1, inner=300)])
    assert size(out) == TIMELINE_MAX and approval in out and len(out[-1]["steps"]) == 198
    assert out[-1]["dropped"] == 3 * 61 + 1 + 301 - 200


def test_only_protected_events_still_leave_room_for_the_last():
    out = fit_timeline([{"k": "limit", "tool": "t", "count": 1}] * 300 + [{"k": "model"}])
    assert len(out) == TIMELINE_MAX and out[-1] == {"k": "model", "dropped": 101}
