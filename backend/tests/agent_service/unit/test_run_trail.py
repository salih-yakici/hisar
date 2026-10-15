"""Koşu birikimlerinin araç iletisi `artifact`'ında taşınması (H20 adım 7b): gidiş-dönüş, iç içe adım, bozuk veri."""
import json
import uuid

from apps.agent_service.domain import run_trail
from apps.agent_service.domain.agent import Source, Step


def test_round_trip_is_plain_json_and_keeps_nested_steps():
    child = Step("mcp:jira/createJiraIssue", {"summary": "x"}, True, count=1)
    steps = [Step("asistan:jira", {"soru": "x"}, True, children=(child,)), Step("search_documents", {}, False,
                                                                                  "timeout", empty=True)]
    sources = [Source(1, uuid.uuid4(), "izin.md", ("Madde 2",), 3)]
    packed = run_trail.pack(steps, sources, [{"k": "tool", "tool": "search_documents", "ok": False, "ms": 12}])
    assert json.loads(json.dumps(packed)) == packed                          # checkpoint'e düz JSON olarak girer
    assert run_trail.unpack(packed) == (steps, sources, [{"k": "tool", "tool": "search_documents", "ok": False,
                                                           "ms": 12}])


def test_foreign_or_broken_artifact_is_ignored():
    assert run_trail.unpack(None) == ([], [], [])
    assert run_trail.unpack({"baska": 1}) == ([], [], [])
    assert run_trail.unpack({"hisar": {"sources": [{"n": "x"}]}}) == ([], [], [])
