"""Bağlam bütçesi (ADR-032): geçmiş penceresi, eski araç çıktılarının kısaltılması (başvurulu yer tutucu, BG),
sığmayan istek reddi."""
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from modules.harness.domain.browser import PAGE_CLEARED
from modules.harness.domain.context import compacted, current_question, input_budget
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
    assert n == 2 and [m.content for m in out][1::2] == [compacted("t1", "araç", 6000), compacted("t2", "araç", 6000)]
    assert [m.content == "x" * 6000 for m in out] == [False, False, False, False, True]
    assert TOKEN_COUNTER(out) <= 3000 and msgs[1].content == "x" * 6000              # girdi değişmez
    same, n = compact_tool_results(msgs, budget=100_000)
    assert n == 0 and same == msgs


def _parallel(cids, size=6000, name="ara"):
    return [AIMessage("", tool_calls=[{"id": c, "name": name, "args": {}} for c in cids]),
            *[ToolMessage("x" * size, tool_call_id=c, name=name) for c in cids]]


def test_parallel_results_of_the_last_turn_are_not_cut():
    """BGD B (sürüm 2): aynı `AIMessage`'ın iki paralel sonucu birlikte sığıyorsa kesilmez; bütçe önceki turların
    kesilmesiyle tutulur."""
    msgs = [HumanMessage("soru"), *_parallel(["a1"]), *_parallel(["a2"]), *_parallel(["p1", "p2"])]
    for step in (0, 3000):                                     # kademe hedefi son tura uzanmaz (eskiden p1 de)
        out, n = compact_tool_results(msgs, 4600, step)
        assert n == 2 and _cut(out) == {"a1", "a2"} and TOKEN_COUNTER(out) <= 4600
        assert [m.content for m in out[-2:]] == ["x" * 6000] * 2


def test_limit_error_beside_real_result_keeps_both():
    """BGD B: son tur = gerçek okuma sonucu + çerçevenin sınır hata iletisi (`ToolCallLimitMiddleware`); birlikte
    sığıyorlarsa ikisi de korunur, önceki turlar kesilir (eskiden sınır iletisi sonuncu olduğu için gerçek sonuç da
    kesiliyordu)."""
    limit_error = "Tool call limit exceeded. Do not call 'ara' again."
    last = AIMessage("", tool_calls=[{"id": "r1", "name": "read_tool_result", "args": {"ref": "c1"}},
                                     {"id": "c3", "name": "ara", "args": {}}])
    msgs = [HumanMessage("soru"), *_turn("c1", "ara"), *_turn("c2", "ara"), last,
            ToolMessage("x" * 6000, tool_call_id="r1", name="read_tool_result"),
            ToolMessage(limit_error, tool_call_id="c3", name="ara", status="error")]
    for step in (0, 2000):
        out, n = compact_tool_results(msgs, 2500, step)
        assert n == 2 and _cut(out) == {"c1", "c2"} and TOKEN_COUNTER(out) <= 2500
        assert [m.content for m in out[-2:]] == ["x" * 6000, limit_error]


def test_previous_turn_can_be_cut_when_conversation_ends_with_user():
    """BGD B: konuşma kullanıcı iletisiyle bitiyorsa son `AIMessage`'tan sonra araç iletisi yok; önceki turun son
    çıktısı artık muaf değil (tamamı `read_tool_result` ile okunur)."""
    msgs = [HumanMessage("soru"), *_turn("c1", "ara"), AIMessage("Cevap."), HumanMessage("Yeni soru")]
    out, n = compact_tool_results(msgs, budget=1000)
    assert n == 1 and _cut(out) == {"c1"} and TOKEN_COUNTER(out) <= 1000


def test_without_ai_message_second_queue_spares_only_the_last_output():
    """BGD sürüm 2: `AIMessage` yoksa birinci sıra boş; ikinci sıra son araç iletisi hariç en eskiden bütçeye sığana
    kadar keser (`step = 0`'da BG kuralı). Kademe verilmişse hedef kademe katı değil bütçedir."""
    msgs = [HumanMessage("soru"), *[ToolMessage("x" * 6000, tool_call_id=f"t{i}") for i in range(4)]]
    budget = 5000
    for step in (0, 3000):
        out, n = compact_tool_results(msgs, budget, step)
        assert n == 2 and _cut(out) == {"t0", "t1"} and TOKEN_COUNTER(out) <= budget
        assert out[-1].content == "x" * 6000


def test_last_turn_that_does_not_fit_falls_back_to_the_old_rule():
    """BGD sürüm 2: son turun paralel sonuçları birlikte sığmıyorsa eski kurala dönülür: önce önceki turlar (kademe
    hedefi), sonra son turdan en eskiden, en son araç iletisi hariç, **bütçeye** sığana kadar (kademe katına değil);
    hata yok, en son araç iletisi aynen kalır."""
    from modules.harness.services.harness import BudgetEdit
    msgs = [HumanMessage("soru"), *_turn("c1", "ara"), *_parallel(["p1", "p2", "p3"])]
    for step in (0, 3000):
        out, n = compact_tool_results(msgs, 5000, step)
        assert n == 2 and _cut(out) == {"c1", "p1"} and TOKEN_COUNTER(out) <= 5000      # p2 de kesilmez (kademe değil)
        assert [m.content for m in out[-2:]] == ["x" * 6000] * 2
        edited = list(msgs)
        BudgetEdit(5000, step=step).apply(edited, count_tokens=TOKEN_COUNTER)          # hata yok
        assert _cut(edited) == {"c1", "p1"} and edited[-1].content == "x" * 6000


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
    assert contents[:1] == [compacted("c1", "ara", 6000)] and contents[1:] == ["x" * 6000] * 2   # sığacak kadar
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


def _turn(cid, name, args=None, size=6000):
    return [AIMessage("", tool_calls=[{"id": cid, "name": name, "args": args or {}}]),
            ToolMessage("x" * size, tool_call_id=cid, name=name)]


def test_placeholder_is_referenced_and_deterministic():
    """BG: yer tutucu iletiye özgü (başvuru, araç, karakter) ve aynı durumda her çağrıda aynı metin (önek korunur)."""
    msgs = [HumanMessage("soru"), *_turn("c1", "jira_search"), *_turn("c2", "jira_search")]
    first, _ = compact_tool_results(msgs, budget=2500)
    second, _ = compact_tool_results(msgs, budget=2500)
    assert first[2].content == compacted("c1", "jira_search", 6000) == second[2].content
    assert "read_tool_result ile oku: ref=c1" in first[2].content and "tahmin etme" in first[2].content
    assert [m.content for m in first] == [m.content for m in second] and msgs[2].content == "x" * 6000


def test_page_cleanup_mark_is_kept_and_browser_output_becomes_page_cleared():
    """Ş5: aynı geçişte sayfa temizliğinin işaretlediği ileti yeniden kesilmez (`PAGE_CLEARED` kalır); bütçenin kestiği
    tarayıcı çıktısı da `PAGE_CLEARED` olur (sayfa yeniden açılır, okuma aracında yok)."""
    from langchain.agents.middleware import ClearToolUsesEdit

    from modules.harness.services.harness import BudgetEdit
    pages = ClearToolUsesEdit(trigger=100, keep=3, exclude_tools=["jira_search"], placeholder=PAGE_CLEARED)
    msgs = [HumanMessage("soru"), *_turn("b1", "browser_snapshot"), *_turn("b2", "browser_snapshot"),
            *_turn("j1", "jira_search"), *_turn("j2", "jira_search")]
    pages.apply(msgs, count_tokens=TOKEN_COUNTER)
    assert [m.content for m in msgs if isinstance(m, ToolMessage)][0] == PAGE_CLEARED       # yalnızca b1 (keep=3)
    BudgetEdit(2500).apply(msgs, count_tokens=TOKEN_COUNTER)
    tools = [m.content for m in msgs if isinstance(m, ToolMessage)]
    assert tools == [PAGE_CLEARED, PAGE_CLEARED, compacted("j1", "jira_search", 6000), "x" * 6000]
    assert msgs[2].response_metadata["context_editing"]["cleared"]                         # işaret duruyor


def test_read_result_placeholder_points_to_original_ref():
    """Okuma aracının kesilen sonucu özgün başvuruyu gösterir: iç içe başvuru oluşmaz."""
    msgs = [HumanMessage("soru"), *_turn("c1", "jira_search", size=300),
            *_turn("r1", "read_tool_result", {"ref": "c1"}), *_turn("r2", "read_tool_result")]
    out, _ = compact_tool_results(msgs, budget=500)
    contents = [m.content for m in out if isinstance(m, ToolMessage)]
    assert contents[1] == compacted("c1", "jira_search", 6000) and "ref=r1" not in contents[1]
    listing, _ = compact_tool_results([HumanMessage("s"), *_turn("r0", "read_tool_result"), *_turn("c9", "x")], 100)
    assert listing[2].content == compacted("", "read_tool_result", 6000) and "ref=" not in listing[2].content
    assert "ref vermeden çağır, listeden seç" in listing[2].content


def _cut(out):
    return frozenset(m.tool_call_id for m in out if isinstance(m, ToolMessage) and str(m.content).startswith("("))


def test_batched_cut_changes_only_when_step_is_crossed():
    """BG adım 5 (K5′): durum adım adım büyürken kesilen küme yalnızca kademe aşılınca değişir; bütçe her çağrıda
    tutulur. Gereken kesme `ceil(aşım / kademe) × kademe`, en eskiden."""
    from math import ceil
    budget, step, msgs = 3000, 1500, [HumanMessage("soru")]
    seen: dict[int, frozenset[str]] = {}
    for i in range(14):
        msgs = [*msgs, *_turn(f"c{i}", "ara", size=900)]
        out, _ = compact_tool_results(msgs, budget, step)
        assert TOKEN_COUNTER(out) <= budget                                             # bütçe tutulur
        total = TOKEN_COUNTER(msgs)
        level = ceil((total - budget) / step) if total > budget else 0
        assert seen.setdefault(level, _cut(out)) == _cut(out)                           # kademe içinde aynı küme
    assert len(seen) >= 3 and sorted(len(s) for s in seen.values()) == [len(s) for s in seen.values()]
    plain = [_cut(compact_tool_results(msgs[:k], budget)[0]) for k in range(3, len(msgs) + 1, 2)]
    assert len(set(plain)) > len(seen)                         # kademesiz: neredeyse her büyümede bir çıktı daha


def test_without_step_behaviour_is_unchanged():
    """Özet katmanı yoksa kademe verilmez (0): bugünkü "sığacak kadar" davranışı."""
    from modules.harness.services.harness import BudgetEdit, context_budget
    msgs = [HumanMessage("soru"), *_turn("c1", "ara"), *_turn("c2", "ara"), *_turn("c3", "ara")]
    assert compact_tool_results(msgs, 5000, 0) == compact_tool_results(msgs, 5000)
    assert _cut(compact_tool_results(msgs, 5000)[0]) == {"c1"}                          # sığacak kadar: bir çıktı
    assert _cut(compact_tool_results(msgs, 5000, 3000)[0]) == {"c1", "c2"}              # kademe katı: iki çıktı
    edit = next(e for e in context_budget(5000, lambda used: None, step=3000).edits if isinstance(e, BudgetEdit))
    assert edit.step == 3000 and BudgetEdit(5000).step == 0


def test_step_does_not_change_refusal_without_tool_outputs():
    """Araç çıktısı olmayan konuşma (ör. eval-compaction ozet-guvenlik-duvari: uzun cevaplı sohbet turları) bütçeyi
    aşarsa kademe sonucu değiştirmez: kesilecek çıktı yok, iki durumda da `context_too_long`."""
    import pytest

    from hisar_core.errors import AppError
    from modules.harness.services.harness import BudgetEdit
    talk = [m for _ in range(4) for m in (HumanMessage("x" * 300), AIMessage("x" * 6000))] + [HumanMessage("soru")]
    for step in (0, 1500):
        with pytest.raises(AppError) as e:
            BudgetEdit(5000, step=step).apply(list(talk), count_tokens=TOKEN_COUNTER)
        assert e.value.code == "context_too_long"


def _short_then_big():
    msgs = [HumanMessage("q")]
    for i, body in enumerate(["ok"] * 5 + ["x" * 900, "y" * 300]):
        cid = f"call_{i:024d}"
        msgs += [AIMessage("", tool_calls=[{"name": "search_documents", "args": {}, "id": cid, "type": "tool_call"}]),
                 ToolMessage(body, tool_call_id=cid, name="search_documents")]
    return msgs


def test_short_outputs_are_never_replaced_by_a_longer_placeholder():
    """İnceleme bulgusu: başvurulu yer tutucu (~57 token) "ok" gibi kısa çıktıdan uzun; kesmek toplamı büyütüp eskiden
    sığan bağlamı `context_too_long`'a düşürüyordu. Kısa çıktı aynen kalır, büyük çıktı kesilir, bütçe tutulur."""
    msgs = _short_then_big()
    budget = TOKEN_COUNTER(msgs) - 50
    for step in (0, 20, 400):
        out, n = compact_tool_results(msgs, budget, step)
        tools = [m.content for m in out if isinstance(m, ToolMessage)]
        assert tools[:5] == ["ok"] * 5 and tools[6] == "y" * 300                       # kısalar ve sonuncu aynen
        assert n == 1 and tools[5].startswith("(") and TOKEN_COUNTER(out) <= budget


def test_budget_edit_fits_when_only_short_outputs_precede():
    """Aynı senaryo çerçevenin düzenlemesinde: eskiden sığan bağlam yine sığar (hata yok)."""
    from modules.harness.services.harness import BudgetEdit
    msgs = _short_then_big()
    budget = TOKEN_COUNTER(msgs) - 50
    for step in (0, 400):
        edited = list(msgs)
        BudgetEdit(budget, step=step).apply(edited, count_tokens=TOKEN_COUNTER)
        assert TOKEN_COUNTER(edited) <= budget
