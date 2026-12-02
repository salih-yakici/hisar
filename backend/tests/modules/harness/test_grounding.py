"""Kaynak korumasının tek kuralı (RM adım 3, `domain/grounding.py`): sabit "bulunamadı" yalnızca doküman araması ya da
okuması koşmuş turda; akışın tutma kararı aynı kuraldan."""
import uuid
from dataclasses import replace

import pytest

from modules.harness.domain.agent import AgentResult, Step
from modules.harness.domain.assistant import DOCUMENT_ASSISTANT, NO_COLLECTIONS_ANSWER, NOT_FOUND_ANSWER
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.grounding import searched, undecided, ungrounded
from modules.harness.services.run_result import finish_answer

DOC = replace(DOCUMENT_ASSISTANT, tools=("search_documents", "get_document", "list_documents", "calculate"))


def step(tool, ok=True):
    return Step(tool, {}, ok, None if ok else "failed")


def check(steps, sources=(), *, assistant=DOC, attached=False, decided=False, needs_documents=True):
    return ungrounded(assistant, steps, list(sources), attached=attached, decided=decided,
                      needs_documents=needs_documents)


def test_no_search_and_no_sources_needs_no_fixed_answer():
    assert not check([])
    assert not check([step("write_todos")])


@pytest.mark.parametrize("steps", [[step("search_documents")], [step("search_documents", ok=False)],
                                   [step("get_document", ok=False)], [step("get_document")]])
def test_search_or_read_ran_without_sources_needs_fixed_answer(steps):
    assert searched(steps) and check(steps)


def test_sources_ground_the_answer():
    assert not check([step("search_documents")], sources=["kaynak"])


@pytest.mark.parametrize("tool", ["list_documents", "calculate", "mcp:ik:izin_bakiyesi", "assistant:hukuk",
                                  "sub_task:rapor"])
def test_successful_grounding_step_without_sources_keeps_answer(tool):
    assert not check([step("search_documents"), step(tool)])
    assert check([step("search_documents"), step(tool, ok=False)])        # başarısız adım dayanak değil


def test_attachment_and_approval_turn_keep_answer():
    steps = [step("search_documents")]
    assert not check(steps, attached=True)
    assert not check(steps, decided=True)


def test_assistant_without_source_guard_never_replaces():
    assert not check([step("search_documents")], assistant=replace(DOC, require_sources=False))


def test_answer_that_needs_no_documents_is_never_replaced():
    """AKK (f): koruma ön kontrolü `HAYIR` dediyse (`needs_documents=False`) arama koşmuş olsa da sabit cevap yok."""
    for steps in ([step("search_documents")], [step("get_document", ok=False)]):
        assert check(steps) and not check(steps, needs_documents=False)


def test_undecided_until_a_document_read_runs():
    """Akış: arama koşmadıysa koruma henüz karar veremez (metin ileti bitene kadar tutulur)."""
    assert undecided(DOC, [], [], attached=False, decided=False)
    assert undecided(DOC, [step("write_todos")], [], attached=False, decided=False)
    for steps in ([step("search_documents")], [step("get_document", ok=False)], [step("mcp:ik:izin")]):
        assert not undecided(DOC, steps, [], attached=False, decided=False)
    assert not undecided(DOC, [], [], attached=True, decided=False)
    assert not undecided(DOC, [], [], attached=False, decided=True)
    only_list = replace(DOC, tools=("list_documents",))         # okuma aracı yok: koruma hiç karar vermez
    assert not undecided(only_list, [], [], attached=False, decided=False)
    assert not undecided(replace(DOC, require_sources=False), [], [], attached=False, decided=False)


class _Library:
    async def collection_names(self, tenant_id, collection_ids):
        return ("İK",)


@pytest.mark.parametrize("steps, collections, needs_documents, expected", [
    ([], ("c",), True, "Merhaba!"),                                                   # arama koşmadı: model metni
    ([step("search_documents")], ("c",), True, NOT_FOUND_ANSWER),
    ([step("search_documents", ok=False)], (), True, NO_COLLECTIONS_ANSWER),
    ([step("get_document", ok=False)], ("c",), True, NOT_FOUND_ANSWER),
    ([step("search_documents"), step("assistant:hukuk")], ("c",), True, "Merhaba!"),  # alt asistan dayanağı
    ([step("search_documents")], ("c",), False, "Merhaba!"),               # AKK: ön kontrol HAYIR, aynı girdi
])
async def test_finish_answer_uses_the_single_rule(steps, collections, needs_documents, expected):
    caller = CallerKey(key="sk", tenant_id=uuid.uuid4(), alias="a", team_id="t")
    result = await finish_answer(AgentResult(answer="", steps=list(steps)), "Merhaba!", DOC, [], collections,
                                 attached=False, caller=caller, library=_Library(), needs_documents=needs_documents)
    assert result.answer == expected
    assert bool(result.not_found) == (expected != "Merhaba!")
