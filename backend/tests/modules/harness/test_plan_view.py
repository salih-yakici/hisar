"""Planlayıcının görünümü (GNS adım 5, `plan_view.py`): bütçe, bu tur, tamamlanmamış çağrı ve "başarılı sonuç"."""
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from modules.harness.domain import run_trail
from modules.harness.domain.agent import Step
from modules.harness.services.plan_view import planner_view
from modules.harness.services.token_budget import TOKEN_COUNTER

QUESTION = HumanMessage("8 yıldır çalışıyorum, yıllık kaç gün iznim var?")


def pair(cid, text, step=None, **extra):
    """Araç çağrısı ve sonucu; adım koşudaki gibi iletinin `artifact`'ında."""
    step = step or Step("search_documents", {}, True, None)
    return [AIMessage("", tool_calls=[{"name": "search_documents", "args": {"query": cid}, "id": cid}]),
            ToolMessage(text, tool_call_id=cid, name="search_documents", artifact=run_trail.pack([step], [], []),
                        **extra)]


def running(*ids):
    """Koşan tur: sonucu henüz olmayan çağrılar."""
    return AIMessage("", tool_calls=[{"name": "write_todos", "args": {}, "id": i} for i in ids])


def kinds(view):
    return [m.type for m in view.messages]


def test_old_large_results_are_shortened_and_question_and_last_result_stay():
    turn = [*pair("a", "x" * 9000), *pair("b", "y" * 9000), *pair("c", "izin 20 gün"), running("p")]
    view = planner_view([QUESTION, *turn], 1500, results=True)
    assert kinds(view) == ["human", *["ai", "tool"] * 3] and view.messages[0].content == QUESTION.content
    assert view.messages[-1].content == "izin 20 gün" and TOKEN_COUNTER(view.messages) <= 1500
    assert "xxxx" not in str(view.messages) and view.supported == 1        # yer tutucu dayanak sayılmaz


def test_last_result_too_large_alone_gives_no_results_but_keeps_the_question():
    turn = [*pair("a", "x" * 3000), *pair("b", "y" * 3000), *pair("c", "z" * 30000), running("p")]
    view = planner_view([QUESTION, *turn], 5000, results=True)
    assert view.messages == [QUESTION] and not view.results and view.supported == 0


def test_only_this_turns_results_and_no_reasoning_or_unfinished_call():
    before = [HumanMessage("Önceki soru"), *pair("old", "ESKİ-SONUÇ"), AIMessage("Önceki cevap")]
    rejected = ToolMessage("sınır doldu", tool_call_id="r2", name="search_documents", status="error")
    view = planner_view([*before, QUESTION, *pair("a", "yeni"), running("p", "r2"), rejected], 5000, results=True)
    assert kinds(view) == ["human", "ai", "human", "ai", "tool"] and "ESKİ-SONUÇ" not in str(view.messages)
    assert view.supported == 1


def test_not_allowed_or_no_result_yet_is_the_plain_conversation():
    messages = [QUESTION, *pair("a", "yeni"), running("p")]
    assert planner_view(messages, 5000, results=False).messages == [QUESTION]
    view = planner_view([QUESTION, running("p")], 5000, results=True)
    assert view.messages == [QUESTION] and not view.results


def test_support_is_read_from_the_steps_not_the_text():
    def supported(step=None, **extra):
        return planner_view([QUESTION, *pair("a", "[hata] sözü geçen metin", step, **extra), running("p")], 5000,
                            results=True).supported
    ok, dry = Step("mcp:Jira/ara", {}, True, None), Step("mcp:Jira/ac", {}, True, None, dry_run=True)
    assert supported() == 1 and supported(status="error") == 0
    assert supported(response_metadata={"context_editing": {"cleared": True}}) == 0
    for step in (dry, Step("x", {}, False, "rejected"), Step("x", {}, True, None, pending=True),
                 Step("x", {}, True, None, empty=True), Step("sub_task:general", {}, True, None, children=(dry,)),
                 *(Step(name, {}, True, None) for name in ("current_time", "read_tool_result", "search_tools",
                                                           "skill:izin", "read_skill", "remember_user"))):
        assert supported(step) == 0, step
    assert supported(Step("sub_task:general", {}, True, None, children=(dry, ok))) == 1
