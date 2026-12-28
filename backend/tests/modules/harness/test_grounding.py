"""Aramanın kaynak bulamadığı olgusu (`domain/grounding.py`, AHD): doküman araması ya da okuması koştu, kaynak yok,
dayanak sayılan başka başarılı adım yok. Olgu cevabı değiştirmez."""
import uuid
from dataclasses import replace

import pytest

from hisar_core.errors import AppError
from modules.harness.domain.agent import AgentResult, Step
from modules.harness.domain.assistant import DOCUMENT_ASSISTANT
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.grounding import no_sources, searched
from modules.harness.services.run_result import finish_answer

DOC = replace(DOCUMENT_ASSISTANT, tools=("search_documents", "get_document", "list_documents", "calculate"))


def step(tool, ok=True):
    return Step(tool, {}, ok, None if ok else "failed")


def check(steps, sources=(), *, assistant=DOC, attached=False, decided=False):
    return no_sources(assistant, steps, list(sources), attached=attached, decided=decided)


def test_no_search_is_not_a_missing_source():
    assert not check([])
    assert not check([step("write_todos")])


@pytest.mark.parametrize("steps", [[step("search_documents")], [step("search_documents", ok=False)],
                                   [step("get_document", ok=False)], [step("get_document")]])
def test_search_or_read_ran_without_sources(steps):
    assert searched(steps) and check(steps)


def test_sources_ground_the_answer():
    assert not check([step("search_documents")], sources=["kaynak"])


@pytest.mark.parametrize("tool", ["list_documents", "calculate", "mcp:ik:izin_bakiyesi", "assistant:hukuk",
                                  "sub_task:rapor"])
def test_successful_grounding_step_counts_without_sources(tool):
    assert not check([step("search_documents"), step(tool)])
    assert check([step("search_documents"), step(tool, ok=False)])        # başarısız adım dayanak değil


def test_attachment_and_approval_turn_are_not_recorded():
    steps = [step("search_documents")]
    assert not check(steps, attached=True)
    assert not check(steps, decided=True)


def test_assistant_without_document_tools_is_not_tracked():
    assert not check([step("search_documents")], assistant=replace(DOC, tracks_sources=False))


def test_sub_assistant_without_sources_is_not_an_anchor():
    """AHD: kaynak bulamayan alt asistanın adımı başarılıdır, ama kökün olgusunda dayanak sayılmaz."""
    assert check([step("search_documents"), replace(step("assistant:hukuk"), not_found=True)])


class _Library:
    async def collection_names(self, tenant_id, collection_ids):
        return ("İK",)


@pytest.mark.parametrize("steps, collections, reason", [
    ([], ("c",), None),
    ([step("search_documents")], ("c",), "no_match"),
    ([step("search_documents", ok=False)], (), "no_collections"),
    ([step("get_document", ok=False)], ("c",), "no_match"),
    ([step("search_documents"), step("assistant:hukuk")], ("c",), None),
])
async def test_finish_answer_records_the_fact_and_keeps_the_models_text(steps, collections, reason):
    caller = CallerKey(key="sk", tenant_id=uuid.uuid4(), alias="a", team_id="t")
    text = " Yirmi gün [İzin, Madde 4] [9]. "                    # atıf da onarılmaz, metin aynen
    result = await finish_answer(AgentResult(answer="", steps=list(steps)), text, DOC, [], collections,
                                 attached=False, caller=caller, library=_Library())
    assert result.answer == text and result.not_found == reason


async def test_empty_answer_after_an_empty_search_is_an_honest_error():
    caller = CallerKey(key="sk", tenant_id=uuid.uuid4(), alias="a", team_id="t")
    with pytest.raises(AppError) as exc:
        await finish_answer(AgentResult(answer="", steps=[step("search_documents")]), " ", DOC, [], ("c",),
                            attached=False, caller=caller, library=_Library())
    assert exc.value.code == "empty_answer"
