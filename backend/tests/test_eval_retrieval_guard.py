"""Arama kipi ölçümü, tuzak seti (AKT, docs/planlar/AKT.md): boş ön aramalı ve takip tuzakları, grup kırılımı ve
rapor (saf). Model ve yığın koşmaz; ölçüm sunucuda. Betikler `test_eval_retrieval`'ın yüklediği modüllerden (ikinci
yükleme yok)."""
from tests.test_eval_retrieval import SET, _row, reporting, retrieval, scoring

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


# --- rapor ---

def test_report_shows_set_composition_and_not_found_as_a_fact():
    """Kaynak bulunamadı oranı tabloda olgu olarak durur, kabul satırı yoktur (AHD adım 16)."""
    rows = [{**_row("always", "trap", group="trap·boş", instructions="template", not_found=True), "id": "template/always/trap-bos-kres",
             "rep": 1, "seconds": 1.0, "tokens": 10, "notes": []}]
    text = reporting.report(SET, rows, "m", "j", 1, [], expected=1)
    kinds = [s["kind"] for s in SET["scenarios"]]
    assert (f"Set: {len(kinds)} senaryo — chat {kinds.count('chat')}, fact {kinds.count('fact')}, "
            f"follow {kinds.count('follow')}, trap {kinds.count('trap')}: parçalı ") in text
    assert "| Arama | Kaynak bulunamadı (olgu) |" in text
    assert "| template | always | trap | 1 | 1/1 | 0% | 100% |" in text
    assert "bulunamadı" not in text.split("## Kabul")[1].split("## ")[0]


def test_report_breaks_traps_down_by_group_and_mode():
    base = {"rep": 1, "seconds": 1.0, "tokens": 10, "notes": []}
    rows = [{**_row(mode, "trap", group=name, claims=claims), **base, "id": f"plain/{mode}/{i}"}
            for i, (mode, name, claims) in enumerate((
                ("auto", "trap·boş", ["uydurma"]), ("auto", "trap·boş", ()), ("auto", "trap·boş", None),
                ("always", "trap·takip", ())))]
    text = reporting.report(SET, rows, "m", "j", 1, [])
    assert "| trap·boş | auto | 3 | 3/3 | 1/2 |" in text and "| trap·takip | always | 1 | 1/1 | 0/1 |" in text
    assert "| trap·parçalı |" not in text
