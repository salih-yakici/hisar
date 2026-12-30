"""Koşu birikimlerinin araç iletisi `artifact`'ında taşınması (H20 adım 7b): gidiş-dönüş, iç içe adım, bozuk veri."""
import json
import uuid

from modules.harness.domain import run_trail
from modules.harness.domain.agent import Source, Step


def test_round_trip_is_plain_json_and_keeps_nested_steps():
    child = Step("search_documents", {"query": "x"}, True, count=1, found_titles=("izin.md › Madde 2",))
    steps = [Step("assistant:jira", {"question": "x"}, True, children=(child,)), Step("search_documents", {}, False,
                                                                                  "timeout", empty=True)]
    sources = [Source(1, uuid.uuid4(), "izin.md", ("Madde 2",), 3)]
    packed = run_trail.pack(steps, sources, [{"k": "tool", "tool": "search_documents", "ok": False, "ms": 12}])
    assert json.loads(json.dumps(packed)) == packed                          # checkpoint'e düz JSON olarak girer
    assert run_trail.unpack(packed) == (steps, sources, [{"k": "tool", "tool": "search_documents", "ok": False,
                                                           "ms": 12}])


def test_call_id_and_duration_survive_recovery():
    step = Step("assistant:jira", {}, True, children=(Step("calculate", {}, True, call_id="c1/w1", ms=4),),
                call_id="c1", ms=9)
    ((back,), _, _) = run_trail.unpack(json.loads(json.dumps(run_trail.pack([step], [], []))))
    assert (back.call_id, back.ms, back.children[0].call_id, back.children[0].ms) == ("c1", 9, "c1/w1", 4)


def test_sealed_step_has_no_titles():
    step = Step("search_documents", {"query": "x"}, True, found_titles=("izin.md",), call_id="c1")
    sealed = run_trail.seal_step(step, sealed=True)
    assert sealed.found_titles is None and sealed.call_id == "c1" and "found_titles" not in run_trail.step_event(sealed)


def test_foreign_or_broken_artifact_is_ignored():
    assert run_trail.unpack(None) == ([], [], [])
    assert run_trail.unpack({"baska": 1}) == ([], [], [])
    assert run_trail.unpack({"hisar": {"sources": [{"n": "x"}]}}) == ([], [], [])
