"""Bağlam bütçesi (ADR-032): geçmiş penceresi, eski araç çıktılarının kısaltılması, sığmayan istek reddi."""
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from modules.harness.domain.context import COMPACTED, current_question, input_budget
from modules.harness.services.context_summary import fit_history
from modules.harness.services.token_budget import TOKEN_COUNTER, compact_tool_results


def _msg(role, n_chars):
    return {"role": role, "content": "x" * n_chars}


def test_budget():
    assert input_budget(context=16384, output_cap=8000, request_input_cap=100000) == 16384 - 8000 - 1024
    assert input_budget(context=65536, output_cap=8000, request_input_cap=20000) == 20000      # kurum tavanı
    assert input_budget(context=4096, output_cap=8000, request_input_cap=100000) == 0


def test_fit_history_keeps_latest_and_drops_oldest():
    history = [_msg("user", 3000), _msg("assistant", 3000), _msg("user", 3000), _msg("assistant", 3000),
               _msg("user", 300)]
    kept, dropped = fit_history(history, budget=1500)          # soru 106, her eski ileti 1006 / 1007 token
    assert kept[-1] == history[-1] and dropped == 3 and kept == history[-2:]
    kept, dropped = fit_history(history, budget=10)            # bütçe küçük olsa da soru gider
    assert kept == [history[-1]] and dropped == 4
    assert fit_history([], 100) == ([], 0)


def test_compact_tool_results_spares_latest():
    msgs = [HumanMessage("x" * 30), ToolMessage("x" * 6000, tool_call_id="t1"), AIMessage("x" * 30),
            ToolMessage("x" * 6000, tool_call_id="t2"), ToolMessage("x" * 6000, tool_call_id="t3")]
    out, n = compact_tool_results(msgs, budget=3000)          # araç çıktısı 2006 token
    assert n == 2 and [m.content == COMPACTED for m in out] == [False, True, False, True, False]
    assert TOKEN_COUNTER(out) <= 3000 and msgs[1].content != COMPACTED              # girdi değişmez
    same, n = compact_tool_results(msgs, budget=100_000)
    assert n == 0 and same == msgs


def test_budget_edit_compacts_until_fit_and_refuses_when_impossible():
    """H20 adım 4: aynı kural çerçevenin ContextEditingMiddleware'i içinde (BudgetEdit)."""
    import pytest

    from hisar_core.errors import AppError
    from modules.harness.services.harness import BudgetEdit

    def tool(i):
        return [AIMessage("", tool_calls=[{"id": f"c{i}", "name": "ara", "args": {}}]),
                ToolMessage("x" * 6000, tool_call_id=f"c{i}")]
    messages = [HumanMessage("x" * 30), *tool(1), *tool(2), *tool(3)]
    seen: list[int] = []
    BudgetEdit(5000, seen.append).apply(messages, count_tokens=len)
    contents = [m.content for m in messages if isinstance(m, ToolMessage)]
    assert contents[:1] == [COMPACTED] and contents[1:] == ["x" * 6000] * 2     # yalnızca sığacak kadar
    assert seen and seen[0] <= 5000
    with pytest.raises(AppError) as e:                                          # sonuncusu korunur: sığmaz
        BudgetEdit(1000).apply([HumanMessage("x" * 30), *tool(1), *tool(2)], count_tokens=len)
    assert e.value.code == "context_too_long"


def test_current_question_joins_trailing_user_messages():
    u, a = (lambda t: {"role": "user", "content": t}), (lambda t: {"role": "assistant", "content": t})
    assert current_question([u("Merhaba"), a("Buyurun."), u("Anladım."), u(" "), u("Sen kimdin?")]) \
        == "Anladım. Sen kimdin?"
    assert current_question([u("Tek soru")]) == "Tek soru"
    assert current_question([u("Soru"), {"role": "tool", "content": "sonuç"}]) == ""
