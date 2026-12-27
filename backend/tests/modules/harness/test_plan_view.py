"""Planlayıcının görünümü (GNS adım 5, `plan_view.py`): bütçe, bu tur, tamamlanmamış çağrı ve "başarılı sonuç"."""
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.constants import START
from langgraph.graph import MessagesState, StateGraph

from modules.harness.domain import run_trail
from modules.harness.domain.agent import Step
from modules.harness.services.answer_checks import EXECUTED_WRITE, UNKNOWN_WRITE
from modules.harness.services.context_summary import SUMMARY_SOURCE
from modules.harness.services.plan_view import RunStart, planner_view, run_start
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
                                                           "list_documents", "skill:izin", "read_skill", "remember_user"))):
        assert supported(step) == 0, step
    assert supported(Step("sub_task:general", {}, True, None, children=(dry, ok))) == 1


EMPTY = Step("search_documents", {}, True, None, empty=True)


def test_nothing_found_needs_every_search_read_whole_and_empty():
    """KDT şart b: karar adımdan; içeriği görülmeyen, okunamayan ya da yazma taşıyan turda "bulunamadı" denmez."""
    def nothing(*turn, results=True, start=None, room=5000, before=(QUESTION,)):
        view = planner_view([*before, *turn, running("p")], room, results=results, start=start)
        assert not (view.nothing_found and view.supported)
        return view.nothing_found
    empty = pair("a", "[sonuç: boş]", EMPTY)
    assert nothing(*empty, *pair("b", "[sonuç: boş]", EMPTY))
    assert nothing(*empty, *pair("l", "izin.md", Step("list_documents", {}, True, None, count=1)))
    assert nothing(*empty, *pair("t", "09:00", Step("current_time", {}, True, None)))
    assert nothing(*pair("s", "yok", Step("sub_task:general", {}, True, None, children=(EMPTY,))))
    assert not nothing(*empty, results=False)
    for step in (Step("list_documents", {}, True, None, count=1), Step("list_documents", {}, True, None, empty=True),
                 Step("current_time", {}, True, None), Step("list_files", {}, True, None, empty=True),
                 Step("read_file", {}, True, None, empty=True)):
        assert not nothing(*pair("l", "izin.md", step)), step             # yalnız liste ya da dosya: arama yapılmadı
        assert nothing(*empty, *pair("l", "izin.md", step)), step
    read = Step("read_file", {}, True, None)                              # dolu dosya dayanaktır
    assert planner_view([QUESTION, *pair("f", "x", read), running("p")], 5000, results=True).supported == 1
    for other in (read, Step("search_documents", {}, True, None), Step("web_search", {}, False, "failed"),
                  Step("list_documents", {}, False, "failed"), Step("mcp:Jira/ac", {}, True, None, dry_run=True),
                  Step("mcp:Jira/ac", {}, True, None, pending=True),
                  Step("sub_task:general", {}, True, None, children=(EMPTY, Step("ara", {}, False, "failed"))),
                  Step("sub_task:general", {}, False, "timeout", children=(EMPTY,)),
                  Step("ask_assistant", {}, True, None)):
        assert not nothing(*empty, *pair("b", "x", other)), other
    for extra in ({"status": "error"}, {"response_metadata": {"context_editing": {"cleared": True}}},
                  {"additional_kwargs": {EXECUTED_WRITE: True}}, {"additional_kwargs": {UNKNOWN_WRITE: True}}):
        assert not nothing(*empty, *pair("b", "[sonuç: boş]", EMPTY, **extra)), extra
    unreadable = [AIMessage("", tool_calls=[{"name": "x", "args": {}, "id": "u"}]), ToolMessage("y", tool_call_id="u")]
    assert not nothing(*empty, *unreadable)
    full = pair("big", "x" * 9000)
    assert not nothing(*full, *empty, room=1500)                          # dolu sonuç kısaltıldı
    assert not nothing(*pair("big", "x" * 9000, EMPTY), *empty, room=1500)
    assert not nothing(*empty, before=(summary("s1"),), start=RunStart((QUESTION,)))      # tur içi özet
    sibling = planner_view([QUESTION, *empty, running("p", "r2")], 5000, results=True)
    assert not sibling.nothing_found                                      # kardeş aramanın sonucu henüz yok


def summary(mid):
    return HumanMessage("Özet: TC 123", id=mid, additional_kwargs={"lc_source": SUMMARY_SOURCE})


def test_summary_of_this_run_stays_out_of_the_blind_view_and_the_question_comes_back():
    lost = [summary("s1"), *pair("a", "yeni"), running("p")]
    first, cevap = HumanMessage("Bülteni incele"), AIMessage("Hangi ay?")
    start = RunStart((first, cevap, QUESTION))
    blind = planner_view(lost, 5000, results=False, start=start)
    assert blind.messages == [first, cevap, QUESTION]
    big = [summary("s1"), *pair("a", "z" * 30000), running("p")]           # son sonuç sığmıyor: aynı araçsız görünüm
    assert planner_view(big, 5000, results=True, start=start) == blind
    seen = planner_view(lost, 5000, results=True, start=start)
    assert kinds(seen) == ["human", "human", "ai", "tool"] and seen.messages[1] == QUESTION
    kept = planner_view([summary("s1"), QUESTION, *pair("a", "yeni"), running("p")], 5000, results=False,
                        start=start)
    assert kept.messages == [first, cevap, QUESTION]                 # soru durumda: bir kez
    for results in (True, False):                                          # konuşma bulunamadı: planlayıcı çağrılmaz
        assert planner_view(lost, 5000, results=results, start=RunStart()).messages == []


def test_summary_from_an_earlier_turn_of_the_thread_is_part_of_the_conversation():
    view = planner_view([summary("old"), QUESTION, *pair("a", "yeni"), running("p")], 5000, results=False,
                        start=RunStart((QUESTION,), frozenset({"old"})))
    assert [m.id for m in view.messages][0] == "old"


async def test_run_start_reads_the_last_input_of_the_thread():
    graph = StateGraph(MessagesState)
    graph.add_node("cevap", lambda state: {"messages": [AIMessage("tamam")]})
    graph.add_edge(START, "cevap")
    agent, config = graph.compile(checkpointer=InMemorySaver()), {"configurable": {"thread_id": "t"}}
    await agent.ainvoke({"messages": [HumanMessage("ilk", id="q1")]}, config)
    await agent.ainvoke({"messages": [HumanMessage("ikinci", id="q2")]}, config)
    start = await run_start(agent, config, [])
    assert [m.content for m in start.talk] == ["ilk", "tamam", "ikinci"]
    assert "q1" in start.known and "q2" not in start.known and len(start.known) == 2
    assert (await run_start(graph.compile(), config, [*pair("a", "eski"), QUESTION])).talk == (QUESTION,)
