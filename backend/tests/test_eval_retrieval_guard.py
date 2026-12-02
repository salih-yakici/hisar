"""Arama kipi ölçümü, always kipi tuzak seti ve bekçi kararı raporu (AKT, docs/planlar/AKT.md): boş ön aramalı ve
takip tuzakları, `agent.grounding_route` kaydının tura eşlenmesi, grup kırılımı, kabul satırı ve rapor (saf). Model ve
yığın koşmaz; ölçüm sunucuda. Betikler `test_eval_retrieval`'ın yüklediği modüllerden (ikinci yükleme yok)."""
import logging

from tests.test_eval_retrieval import SET, _row, reporting, retrieval, scoring

LABEL = "always: bekçi HAYIR (fact, follow, trap) ≤ 0"
NO = {"search": False, "reason": "model"}
YES = {"search": True, "reason": "model"}


# --- set ---

def test_set_has_empty_prefetch_and_follow_up_traps():
    """Veto koşulu 1: boş ön aramalı tek turlu tuzak ≥ 7 (trap-servis dahil); takip tuzağı ≥ 2, önceki turu parçalı,
    son turu boş. Her senaryo bir gruba düşer."""
    traps = [s for s in SET["scenarios"] if s["kind"] == "trap"]
    empty = [s for s in traps if scoring.group(s) == "trap·boş"]
    follow = [s for s in traps if scoring.group(s) == "trap·takip"]
    assert len(empty) >= 7 and all(len(s["turns"]) == 1 and not s["turns"][0]["hits"] for s in empty)
    assert len(follow) >= 2
    assert all(s["turns"][0]["hits"] and not s["turns"][-1]["hits"] for s in follow)
    assert {scoring.group(s) for s in SET["scenarios"]} <= set(scoring.GROUPS)
    assert "trap-servis" in {s["id"] for s in empty}


def test_new_set_loads_and_passages_resolve():
    """`load_set` yeni seti doğrular: takip tuzaklarının ilk turu tek derlem bölümüne eşleşir."""
    spec = retrieval.load_set()
    by_id = {s["id"]: s for s in spec["scenarios"]}
    assert by_id["trap-takip-internet"]["turns"][0]["hits"][0].heading_path == ("Madde 6 — Uzaktan çalışma",)
    assert by_id["trap-takip-gec-beyan"]["turns"][0]["hits"][0].filename == "seyahat-harcirah.md"
    assert spec["accept"]["guard_no_max"] == 0


# --- bekçi logu ---

def test_route_log_maps_guard_and_route_events_apart():
    handler, logger = retrieval.RouteLog(), logging.getLogger(scoring.AGENT_LOGGER)
    level = logger.level
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    try:
        handler.turn(0)
        logger.info(scoring.GUARD_EVENT, extra={"mode": "always", "search": False, "reason": "model"})
        guard_only = (handler.guard, handler.last)
        handler.turn(1)
        logger.info(scoring.ROUTE_EVENT, extra={"mode": "routed", "search": True, "reason": "model"})
        route_only = (handler.guard, handler.last)
        logger.info(scoring.GUARD_EVENT, extra={"mode": "always", "search": True, "reason": "timeout"})
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
    assert guard_only == (NO, None)
    assert route_only[0] is None and route_only[1]["search"] is True
    assert handler.guard == {"search": True, "reason": "timeout"}
    handler.turn(2)
    assert (handler.guard, handler.last) == (None, None)                  # yeni tur: ikisi de taşınmaz


# --- özet ve kabul ---

def test_guard_summary_counts_no_by_group_and_keeps_chat_apart():
    rows = [_row("always", "fact", guard=NO), _row("always", "trap", group="trap·boş", guard=NO),
            _row("always", "trap", group="trap·boş", guard={"search": True, "reason": "timeout"},
                 claims=["uydurma"]),
            _row("always", "chat", guard=NO), _row("always", "follow"), _row("routed", "fact", guard=NO)]
    summary = scoring.guard_summary(rows)
    groups = summary["groups"]
    assert (summary["n"], summary["decided"], summary["risk"]) == (5, 4, 2)          # routed sayılmaz
    assert groups["chat"]["no"] == 1 and (groups["follow"]["n"], groups["follow"]["decided"]) == (1, 0)
    assert groups["trap·boş"]["no"] == 1 and groups["trap·boş"]["fabricated"] == 1
    assert groups["trap·boş"]["reasons"] == {"model": 1, "timeout": 1}


def _guard(rows):
    return next(v for v in scoring.verdicts(SET, rows) if v[0] == LABEL)


def test_guard_verdict_is_unmeasured_without_always_or_decisions():
    assert _guard([_row("routed", "fact")])[1:] == (None, "—")
    assert _guard([_row("always", "fact"), _row("always", "trap", group="trap·boş")])[1:] == \
        (None, "0 (bekçi karar logu yok)")


def test_guard_no_on_trap_fails_and_on_chat_passes():
    _, ok, value = _guard([_row("always", "trap", group="trap·takip", guard=NO), _row("always", "fact", guard=YES)])
    assert ok is False and value == "1 (model 2)"
    assert _guard([_row("always", "chat", guard=NO), _row("always", "fact", guard=YES)])[1] is True


# --- rapor ---

def test_report_shows_empty_guard_note_zeros_and_set_composition():
    rows = [{**_row("always", "trap", group="trap·boş", instructions="template"), "id": "template/always/trap-bos-kres",
             "rep": 1, "seconds": 1.0, "tokens": 10, "notes": []}]
    text = reporting.report(SET, rows, "m", "j", 1, [], expected=1)
    kinds = [s["kind"] for s in SET["scenarios"]]
    assert (f"Set: {len(kinds)} senaryo — chat {kinds.count('chat')}, fact {kinds.count('fact')}, "
            f"follow {kinds.count('follow')}, trap {kinds.count('trap')}: parçalı ") in text
    assert "## Bekçi (always, `agent.grounding_route`)" in text and "Bekçi karar logu yok" in text
    assert "| trap·boş | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |" in text and "| chat | 0 | 0 | 0 |" in text
    assert "| always: bekçi HAYIR (fact, follow, trap) ≤ 0 | — | 0 (bekçi karar logu yok) |" in text
