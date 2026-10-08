"""Bağlam bütçesi (ADR-032): geçmiş penceresi, eski araç çıktılarının kısaltılması, sığmayan istek reddi."""
from agent_service.domain.context import (
    COMPACTED,
    compact_tool_results,
    estimate_tokens,
    fit_history,
    input_budget,
    total_tokens,
)


def _msg(role, n_chars):
    return {"role": role, "content": "x" * n_chars}


def test_estimate_and_budget():
    assert estimate_tokens("x" * 300) == 100
    assert input_budget(context=16384, output_cap=8000, request_input_cap=100000) == 16384 - 8000 - 1024
    assert input_budget(context=65536, output_cap=8000, request_input_cap=20000) == 20000      # kurum tavanı
    assert input_budget(context=4096, output_cap=8000, request_input_cap=100000) == 0


def test_fit_history_keeps_latest_and_drops_oldest():
    history = [_msg("user", 3000), _msg("assistant", 3000), _msg("user", 3000), _msg("assistant", 3000),
               _msg("user", 300)]
    kept, dropped = fit_history(history, budget=1500)          # soru ~104, her eski ileti ~1004 token
    assert kept[-1] == history[-1] and dropped == 3 and kept == history[-2:]
    kept, dropped = fit_history(history, budget=10)            # bütçe küçük olsa da soru gider
    assert kept == [history[-1]] and dropped == 4
    assert fit_history([], 100) == ([], 0)


def test_compact_tool_results_spares_latest():
    msgs = [_msg("user", 30), _msg("tool", 6000), _msg("assistant", 30), _msg("tool", 6000), _msg("tool", 6000)]
    out, n = compact_tool_results(msgs, budget=3000)          # araç çıktısı ~2004 token
    assert n == 2 and [m["content"] == COMPACTED for m in out] == [False, True, False, True, False]
    assert total_tokens(out) <= 3000 and msgs[1]["content"] != COMPACTED            # girdi değişmez
    same, n = compact_tool_results(msgs, budget=100_000)
    assert n == 0 and same == msgs
