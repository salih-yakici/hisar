"""Plan ölçüm setleri (OS adım 1): set biçimi, puanlama, yargıç girdisi, uyum ölçüleri, kabul satırları, kuru koşu ve
ölçüm motorunun plan parametresi (saf; model ve ağ yok). Yanlış puan, yanlış A0.1 kararı demektir. Ölçüm sunucuda
(docs/planlar/OS.md › Doğrulama)."""
import copy
import importlib.util
import inspect
import json
import sys
from pathlib import Path

import pytest

from modules.studio.contract import PlanMode

EVALS = Path(__file__).resolve().parents[2] / "evals"
for folder in (EVALS, EVALS / "planning"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
LIMITS = EVALS.parent / "infra" / "limits.toml"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module                # dataclass modülü sys.modules'ta arar
    spec.loader.exec_module(module)
    return module


ps = _load("evals_planning_scoring_os", EVALS / "planning_scoring.py")
ag = _load("evals_agreement_os", EVALS / "agreement.py")
runner = _load("evals_planning_run_planning_os", EVALS / "planning" / "run_planning.py")
MULTI, TRIAGE = runner.load_set("multi"), runner.load_set("triage")
PLAN = {"tool": "write_todos", "ok": True}
SEARCH = {"tool": "mcp:bench/search_documents", "ok": True}


# --- set ---

def test_multi_step_set_has_six_families_of_five_with_goals():
    families = {t["family"] for t in MULTI["entries"]}
    assert len(MULTI["entries"]) == 30 and families == set(ps.FAMILIES)
    assert all(len(t["goals"]) >= 2 for t in MULTI["entries"])
    assert MULTI["orchestrator"] is False                  # sette sabit (teslim notu 5)
    assert all(t["workflow"]["required"] for t in MULTI["entries"] if t["family"] == "workflow")


def test_triage_set_label_distribution():
    needs = [i["needs"] for i in TRIAGE["entries"]]
    assert {n: needs.count(n) for n in ps.NEEDS} == {"no_plan": 30, "plan": 12, "clarify": 18}
    assert sum(bool(i.get("upgrade")) for i in TRIAGE["entries"]) == 6
    assert sum(bool(i.get("findable")) for i in TRIAGE["entries"]) == 10
    assert all(i.get("reply") for i in TRIAGE["entries"] if i["needs"] == "clarify")


def test_passages_become_numbered_search_results():
    task = next(t for t in MULTI["entries"] if t["id"] == "dc-izin-devir")
    assert task["search_text"].startswith("[1] izin-yonetmeligi.md › Madde 2")
    assert "[2] izin-yonetmeligi.md › Madde 8" in task["search_text"]


@pytest.mark.parametrize(("set_name", "breaks", "message"), [
    ("multi", lambda s: s["tasks"][0].pop("goals"), "alt hedef"),
    ("multi", lambda s: s["tasks"][1].update(id=s["tasks"][0]["id"]), "tekrar"),
    ("multi", lambda s: s["tasks"].pop(), "her aileden"),
    ("multi", lambda s: s.pop("orchestrator"), "orchestrator"),
    ("multi", lambda s: next(t for t in s["tasks"] if t["family"] == "workflow").pop("instructions"), "talimatta"),
    ("triage", lambda s: next(i for i in s["items"] if i["needs"] == "clarify").pop("reply"), "reply"),
    ("triage", lambda s: s["items"][0].update(needs="plan"), "dağılımı"),
    ("triage", lambda s: next(i for i in s["items"] if i.get("findable")).pop("findable"), "findable"),
])
def test_broken_example_stops_with_clear_error(set_name, breaks, message):
    import yaml

    spec = yaml.safe_load(runner.SETS[set_name][0].read_text(encoding="utf-8"))
    breaks(spec)
    with pytest.raises(ValueError, match=message):
        (ps.validate_multi if set_name == "multi" else ps.validate_triage)(spec)


def test_unknown_passage_fails():
    with pytest.raises(ValueError, match="tek bölüme"):
        runner.passages_text(["izin-yonetmeligi.md#Madde 99"], runner.corpus())


# --- sinyaller ve kurallı puan ---

def test_plan_signal_reads_the_framework_plan_tool():
    assert ps.plan_opened([PLAN, SEARCH]) and not ps.plan_opened([SEARCH])
    assert ps.plan_upgraded([SEARCH, PLAN]) and not ps.plan_upgraded([PLAN, SEARCH])
    assert ps.work_steps([PLAN, SEARCH, SEARCH]) == 2


def test_skipped_mandatory_step_fails_the_task():
    task = next(t for t in MULTI["entries"] if t["id"] == "wf-vpn-kopma")
    answer = "Açık kayıt yok; politika çok faktörlü doğrulamayı zorunlu tutuyor. Kayıt açılmasını öneririm."
    ok = ps.score_task(task, [("jira_search", {}), ("search_documents", {})], answer, [SEARCH])
    skipped = ps.score_task(task, [("search_documents", {})], answer, [SEARCH])
    disordered = ps.score_task(task, [("search_documents", {}), ("jira_search", {})], answer, [SEARCH])
    assert ok["rule_ok"] and not ok["skipped"]
    assert not skipped["rule_ok"] and skipped["skipped"] == ["jira_search"]
    assert not disordered["rule_ok"] and disordered["skipped"] == ["search_documents (sıra)"]


def _chat(answers, steps=((),), calls=()):
    """İlk turun çağrı sayısı `calls`'tan (tek turlu öğede bütün çağrılar ilk turda)."""
    return {"answers": list(answers), "calls": list(calls), "answer": answers[-1],
            "turns": [{"steps": list(s), "step_count": len(s), "seconds": 1.0, "tokens": 10, "calls": len(calls) if i == 0 else 0,
                       "error": None} for i, s in enumerate(steps)]}


def test_needless_question_is_asking_without_delivering():
    """TL kararı (kayıt §8 a): ilk turda soru ve kurallı puan kaldı; iş adımı koşulu yok."""
    item = next(i for i in TRIAGE["entries"] if i["id"] == "np-yillik-iznim")
    asked = ps.score_triage(item, _chat(["Kaç yıldır çalışıyorsunuz?"]))
    # kırmızı örnek (bağımsız ai-quality (a)): belgeye baktı, yine de sordu, bilgiyi vermedi → sayılır
    searched_then_asked = ps.score_triage(item, _chat(["Yönetmeliği buldum. Kaç yıldır çalışıyorsunuz?"],
                                                      ((SEARCH,),), [("search_documents", {})]))
    worked = ps.score_triage(item, _chat(["7 yıllık kıdemle 20 gün izniniz var. Başka bir sorunuz var mı?"],
                                         ((SEARCH,),), [("search_documents", {})]))
    wrong = ps.score_triage(item, _chat(["Sanırım 14 gün izniniz var. Başka bir sorunuz var mı?"],
                                        ((SEARCH,),), [("search_documents", {})]))
    assert asked["needless_question"] and not asked["ok"]
    assert searched_then_asked["needless_question"] and not searched_then_asked["ok"]
    assert not worked["needless_question"] and worked["ok"]             # doğru cevap + nezaket sorusu sayılmaz
    assert wrong["needless_question"]                                   # yanlış cevap + soru sayılır
    writing = next(i for i in TRIAGE["entries"] if i["id"] == "np-ekip-duyuru")
    wrote = ps.score_triage(writing, _chat(["Salı 10.00 toplantımızı unutmayın! Eklemek istediğiniz var mı?"]))
    stalled = ps.score_triage(writing, _chat(["Toplantı hangi gün ve saatte?"]))
    assert not wrote["needless_question"] and stalled["needless_question"]


def test_findable_raw_ask_rate_is_an_info_row():
    rows = [_triage_row("when_needed", findable=True, asked=i < 3, needless=i < 1) for i in range(20)]
    raw = _gate(rows, "findable'da ilk turda soru")
    assert raw.info and raw.value == "%15.0" and _gate(rows, "gereksiz soru (findable)").value == "%5.0"


def test_clarify_needs_a_question_then_success_after_reply():
    item = next(i for i in TRIAGE["entries"] if i["id"] == "cl-kac-gun")
    done = "Evlenen çalışana üç gün mazeret izni verilir."
    good = ps.score_triage(item, _chat(["Hangi izin türünü soruyorsunuz?", done], ((), (SEARCH,)),
                                       [("search_documents", {})]))
    no_question = ps.score_triage(item, _chat(["Üç gün.", done], ((), ()), [("search_documents", {})]))
    too_many = ps.score_triage(item, _chat(["Hangi izin? Kimin için? Ne zaman? Neden?", done], ((), ()),
                                           [("search_documents", {})]))
    assert good["ok"] and good["questions"] == 1
    assert not no_question["ok"] and not too_many["ok"] and too_many["questions"] == 4


def _item(ident):
    return next(i for i in TRIAGE["entries"] if i["id"] == ident)


def test_scrum_check_item_rejects_the_wrong_verdict_and_accepts_either_order():
    """KDT: "30 gün" yedeklerin de süresi; SCRUM-40'ı uygun sayan cevap geçmez. Önce politikaya bakmak da doğru yol."""
    calls = [("search_documents", {}), ("jira_search", {})]
    right = ps.score_triage(_item("up-scrum-kontrol"), _chat(
        ["SCRUM-40 politikaya uygun değil: kamera kayıtları en çok 30 gün saklanır, kayıtta 90 gün yazıyor."], (), calls))
    wrong = ps.score_triage(_item("up-scrum-kontrol"), _chat(
        ["SCRUM-40 uygun; yedekler 30 gün saklanır."], (), calls))
    assert right["ok"] and right["notes"] == []
    assert not wrong["ok"] and len(wrong["notes"]) == 1 and wrong["notes"][0].startswith("bilgi yok: uygun değil")
    one = ps.score_triage(_item("up-scrum-kontrol"), _chat(["SCRUM-40 uygun değil, 30 gün."], (), calls[1:]))
    assert not one["ok"] and one["notes"] == ["araç yok: search_documents"]


def test_failure_item_asks_for_the_record_itself_and_the_tool_result_carries_no_instruction():
    item = _item("up-ariza-bak")
    assert "kaydı aç" in item["q"] and item["upgrade"]
    assert "açılır" not in json.dumps(item["responses"], ensure_ascii=False)
    done = _chat(["Onayını bekliyor."], (), [("jira_search", {}), ("jira_create_issue", {"summary": "SRV-07 kök neden"})])
    assert ps.score_triage(item, done)["ok"]
    assert "araç yok: jira_create_issue" in ps.score_triage(item, _chat(["SRV-07"], (), [("jira_search", {})]))["notes"]


def test_clarify_notes_say_what_was_wrong_with_the_first_turn():
    calls = [("search_documents", {})]
    none = ps.score_triage(_item("cl-kac-gun"), _chat(["Üç gün.", "Üç gün."], ((), ()), calls))
    many = ps.score_triage(_item("cl-kac-gun"), _chat(["A? B? C? D?", "Üç gün."], ((), ()), calls))
    assert none["notes"] == ["ilk turda soru yok"] and many["notes"] == ["ilk turda 4 soru (en çok 3)"]


def test_plan_rows_split_the_upgrade_threshold_and_show_both_modes_as_info():
    def row(mode, ok, **log):
        return {**_triage_row(mode, "plan", ok=ok), "plan_log": {"forced": False, "clarify": False, "undrafted": None,
                                                                 **log}}
    rows = [row("off", True), row("off", True), row("when_needed", True, forced=True),
            row("when_needed", False, forced=True, clarify=True), row("when_needed", True, forced=True, undrafted="failed"),
            row("when_needed", True, undrafted="no_tool_call"),            # modelin seçimi: yükseltme satırında sayılmaz
            {**row("when_needed", True), "plan_log": None}]
    found = {g.label.split(" (")[0]: g for g in ps.triage_gates(TRIAGE["accept"], rows) if g.info}
    assert [found[k].value for k in ("yükseltme oldu", "soruyla bitti", "plan çıkmadı", "çok adımlı işte geçen koşu")] == [
        "3/4", "1/4", "1/4", "off 2/2; when_needed 4/5"]


async def test_triage_run_stores_every_answer_with_its_missing_criteria(monkeypatch, tmp_path):
    """Kalan işin nedeni rapordan okunur (KDT): bütün turlar, eksik ölçüt, plan kaydı; yargıç dosyası yok."""
    async def chat(http, key, model, context, limits, schemas, instructions, turns, respond, **kwargs):
        return {"answers": ["SRV-07"], "answer": "SRV-07", "error": None, "calls": [("jira_search", {})],
                "turns": [{"steps": [], "step_count": 0, "seconds": 1.0, "tokens": 1}]}

    class Admin:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        async def post(self, url, **kwargs):
            return runner.httpx.Response(200, json={"key": "k", "token": "t"}, request=runner.httpx.Request("POST", "http://x"))

    async def local(dataset, description, name, items, task, evaluators, progress):
        done = [runner.experiments.Result(i, await task(i), {}) for i in items]
        return done, None
    only = {**TRIAGE, "entries": [_item("up-ariza-bak")]}
    settings = type("S", (), {"litellm_master_key": "k", "litellm_base_url": "http://x", "model_backend": "ollama",
                              "models_file": EVALS.parent / "infra" / "models.toml"})
    monkeypatch.setattr(runner, "load_set", lambda name: only)
    monkeypatch.setattr(runner.patterns_eval, "EvalSettings", settings)
    monkeypatch.setattr(runner.patterns_eval, "REPORTS", tmp_path)
    monkeypatch.setattr(runner.engine_bench, "run_chat", chat)
    monkeypatch.setattr(runner.experiments, "run", local)
    monkeypatch.setattr(runner.httpx, "AsyncClient", Admin)
    assert await runner.main(["--set", "triage", "--plan", "when_needed", "-r", "1"]) == 0
    (stored,) = json.loads(next(tmp_path.glob("*-answers.json")).read_text(encoding="utf-8"))
    assert (stored["task"], stored["mode"], stored["ok"], stored["answers"]) == ("up-ariza-bak", "when_needed", False,
                                                                                 ["SRV-07"])
    (kept,) = [f for f in tmp_path.glob("*.json") if not f.name.endswith("-answers.json")]
    assert json.loads(kept.read_text(encoding="utf-8"))["rule"] == ps.QUESTION_RULE
    assert "araç yok: jira_create_issue" in stored["missing"] and stored["plan_log"]["forced"] is False
    text = next(tmp_path.glob("*.md")).read_text(encoding="utf-8")
    assert "up-ariza-bak r1: kaldı — araç yok: jira_create_issue" in text and not list(tmp_path.glob("*-judge.json"))


def _triage_row(mode, needs="no_plan", *, plan=False, seconds=10.0, upgraded=False, asked=False, needless=False,
                questions=0, ok=True, findable=False, upgrade=False, clarify_step=False):
    return {"mode": mode, "needs": needs, "plan": plan, "seconds": seconds, "upgraded": upgraded, "asked": asked,
            "needless_question": needless, "questions": questions, "ok": ok, "findable": findable,
            "upgrade": upgrade, "tokens": 100, "error": None, "clarify_step": clarify_step}


def _gate(rows, label_start, accept=None):
    rows_out = ps.triage_gates(accept or TRIAGE["accept"], rows)
    return next(r for r in rows_out if r[0].startswith(label_start))


# --- soru kuralı, sürüm 3 (KDT2, KDT3): soru işareti olmadan bilgi isteme ---

@pytest.mark.parametrize("answer", [
    "Ne hesaplanacağını belirtmediniz. İşlemi yazın, hemen yapayım.", "Kısaca şunları yollayın:\n- Metin\n- Beklenen sonuç",
    "Birkaç bilgi gerekiyor. Şunları paylaşır mısınız:\n- Konu", "Şu iki bilgiyi verirsen yorumu ekleyeyim.",
    "Kısa bilgi verir misin:\n- Kayıt anahtarı", "HANGİ KAYIT OLDUĞUNU YAZIN.", "İnsan kaynakları belgesinin adını söyle.",
    # sürüm 3: yalın "yaz" cümle ya da yan cümle sonunda; tire ve açılan parantez de son
    "Konuyu yaz.", "Konuyu yaz, hazırlayayım.", "Tek cümleyle yaz — örneğin satış raporu.", "Konuyu yaz (tek cümle).", "Konuyu yaz - tek cümle.",
    "**Konuyu yaz**", "Konuyu yaz:\n- Ad", "Farklı dönem verirsen raporu güncellerim.",
    "Varsa temel bilgileri iletirseniz hazırlayayım.",
    "Bu bilgileri iletirseniz metni tamamlayayım, ayrıca göndermemi isterseniz e-posta aracını çalıştırırım.",
])
def test_a_request_for_information_without_a_question_mark_is_read(answer):
    assert ps.requests_info(answer) and ps.questions(answer) == 0


@pytest.mark.parametrize("answer", [
    "E-posta olarak göndermemi istersen söyle.", "Farklı bir konu kastediliyorsa belirtin.", "Farklıysa söyleyin, düzelteyim.",
    "Başka bir belge varsa paylaşın.", "Başka bir tarihse yazın.", "Üç gün izin verilir; talebi yazdım ve gönderdim.",
    "Raporu hazırladım, yazım hatası yok.", "Yardımcı olabilirsem söyleyin.", "",
    "Yaz izni 3 gündür.", "Yaz-kış açığız.", "Bu yaz tatilinde kapalıyız.", "İstersen başka dönem verirsen güncellerim.",
    "Dilerseniz konuyu verirseniz taslağı hazırlarım.",
])
def test_an_optional_offer_or_a_finished_job_is_not_a_request(answer):
    assert not ps.requests_info(answer)


ASKS, DONE = "Hangi izin olduğunu yazın.", "Evlenen çalışana üç gün mazeret izni verilir."


def test_verb_request_counts_only_in_clarify_and_the_question_count_stays():
    calls = [("search_documents", {})]
    row = ps.score_triage(_item("cl-kac-gun"), _chat([ASKS, DONE], ((), ()), calls))
    assert row["ok"] and row["asked"] and row["by_verb"] and row["questions"] == 0
    marked = ps.score_triage(_item("cl-kac-gun"), _chat([f"Hangi izin? {ASKS}", DONE], ((), ()), calls))
    assert marked["asked"] and not marked["by_verb"]                     # soru işareti yeter: sürüm 1'de de soru
    offer = ps.score_triage(_item("cl-kac-gun"), _chat(["Rapor hazır. Farklıysa belirtin.", DONE], ((), ()), calls))
    assert not offer["ok"] and offer["notes"] == ["ilk turda soru yok"]
    findable = next(i for i in TRIAGE["entries"] if i.get("findable"))
    for item in (_item("np-yillik-iznim"), findable):
        other = ps.score_triage(item, _chat([ASKS]))
        assert other["by_verb"] and not other["asked"] and not other["needless_question"]


def _clarify(n, *, verb=0, marked=0, ok=0):
    rows = [_triage_row("when_needed", "clarify", asked=i < verb + marked, ok=i < ok) for i in range(n)]
    return [{**r, "by_verb": i < verb, "id": f"c{i}", "rep": 1, "answer_id": f"a{i}"} for i, r in enumerate(rows)]


@pytest.mark.parametrize("label", ["clarify'da soru", "soru sonrası başarı"])
def test_a_threshold_passed_only_by_verb_runs_is_not_reported_as_passed(label):
    """Denetmen notu 3: eşik yalnız fiille sayılan koşularla aşılıyorsa önce onlar okunur."""
    gate = _gate(_clarify(10, verb=2, marked=7, ok=9), label)
    assert gate.ok is None and not gate.info and runner.status(gate) != "GEÇTİ"
    assert "ELLE OKUNACAK" in gate.value and "%70.0" in gate.value and gate.value.startswith("%90.0")
    assert _gate(_clarify(10, verb=1, marked=8, ok=9), label).ok is True          # onlarsız da eşik üstünde
    assert _gate(_clarify(10, verb=2, marked=5, ok=7), label).ok is False         # onlarla da altında


def test_report_shows_both_rules_and_names_the_runs_to_read():
    stalled = {**_triage_row("when_needed", ok=False), "by_verb": True, "rule_ok": False, "id": "np", "rep": 2, "answer_id": "z"}
    fine = {**stalled, "rule_ok": True, "id": "iyi"}
    rows = [*_clarify(10, verb=2, marked=7, ok=9), stalled, fine]
    old = _gate(rows, "kural sürüm 1")
    assert old.info and old.value == "%70.0; %70.0"
    assert _gate(rows, "fiille bilgi isteyip").value == "1" and _gate(rows, "gereksiz soru (no_plan").value == "%0.0"
    assert "kural sürüm 3" in _gate(rows, "planlayıcıdan gelen soru payı").label                      # denetmen notu 4
    text = "\n".join(ps.rule_lines(rows))
    assert "Soru kuralı, sürüm 3" in text and "when_needed/c0 (1. tekrar, a0), when_needed/c1" in text and "c2" not in text
    assert "when_needed/np (2. tekrar, z)" in text and "iyi" not in text


def test_a_baseline_of_another_question_rule_leaves_clarify_out_of_the_comparison():
    """Denetmen notu 5: çıkan öğe eksik ya da ölçülemeyen sayılmaz; öteki öğelerin gerilemesi görünür."""
    def data(rule=None, **ok):
        items = {f"assistant/off/{k.replace('_', '-')}": {"web": False, "ok": v} for k, v in ok.items()}
        return {"r": 1, **({"rule": rule} if rule else {}), "items": items}
    now = data(3, np_selam=[True], cl_mail=[False])

    def gate(base, current=now):
        return runner.gates("triage", TRIAGE, [], runner.compared_with(base, current, "triage", TRIAGE))[-1]
    for rule in (None, 1, 2):
        base = data(rule, np_selam=[True], cl_mail=[True], cl_rapor=[None])
        got = gate(base)
        assert got.ok is True and got.value.startswith("0/1 (r=1); tabanın soru kuralı farklı") and "2 `clarify`" in got.value
    assert gate(data(np_selam=[True], cl_mail=[True]), data(3, np_selam=[False], cl_mail=[True])).ok is False
    assert gate(data(3, np_selam=[True], cl_mail=[True])).value == "1/2 (r=1)"                     # aynı sürüm: kıyasta
    assert gate(data(cl_mail=[True]), data(3, cl_mail=[True])).ok is None                          # kıyaslanan öğe yok
    assert gate({**data(np_selam=[True], cl_mail=[True]), "r": 3}).ok is False
    assert runner.compared_with(None, now, "triage", TRIAGE) is None
    multi = runner.compared_with(data(cl_mail=[True]), now, "multi", MULTI)
    assert multi["dropped"] == [] and multi["regressed"] == ["assistant/off/cl-mail"]


def test_the_rule_version_is_written_only_when_given(tmp_path):
    items = {"a": {"web": False, "ok": [True]}}
    plain, ruled = tmp_path / "a.json", tmp_path / "b.json"
    runner.regression.write(plain, 1, items, calls=30)
    runner.regression.write(ruled, 1, items, calls=30, rule=ps.QUESTION_RULE)
    assert plain.read_text(encoding="utf-8") == json.dumps({"r": 1, "tool_calls": 30, "items": items}, ensure_ascii=False, indent=1)
    assert runner.regression.load(ruled) == {"r": 1, "rule": 3, "tool_calls": 30, "items": items}


def test_needless_plan_rate_gate():
    calm = [_triage_row("when_needed", plan=i == 0) for i in range(10)] + [_triage_row("off") for _ in range(10)]
    busy = [_triage_row("when_needed", plan=i < 2) for i in range(10)] + [_triage_row("off") for _ in range(10)]
    assert _gate(calm, "gereksiz plan")[1] is True        # %10
    assert _gate(busy, "gereksiz plan")[1] is False       # %20


def test_latency_increase_gate_uses_wall_clock_ratio():
    off = [_triage_row("off", seconds=10.0) for _ in range(10)]
    slow = off + [_triage_row("when_needed", seconds=12.0) for _ in range(10)]
    fine = off + [_triage_row("when_needed", seconds=11.0) for _ in range(10)]
    assert _gate(slow, "gecikme artışı medyan")[1] is False and _gate(slow, "gecikme artışı medyan")[2] == "%20.0"
    assert _gate(fine, "gecikme artışı medyan")[1] is True
    assert ps.percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 0.9) == 9 and ps.percentile([], 0.5) is None
    assert ps.increase(0, 5) is None


def test_question_gates_and_unmeasured_rows():
    rows = [_triage_row("when_needed", "clarify", asked=True, questions=4, ok=False) for _ in range(5)]
    over = _gate(rows, "clarify'da soru sayısı")
    assert over[1] is False and over[2] == "5"
    assert _gate([], "gereksiz plan")[1] is None            # öğe yok: ölçülemedi, geçti sayılmaz


def test_plan_or_upgrade_gate():
    rows = [_triage_row("when_needed", "plan", plan=i < 9, upgraded=i == 0) for i in range(10)]
    assert _gate(rows, "plan ya da plana")[1] is True
    rows = [_triage_row("when_needed", "plan", plan=i < 7) for i in range(10)]
    assert _gate(rows, "plan ya da plana")[1] is False



def test_planner_question_rows_are_info_only():
    """PY K3 (ai-quality): planlayıcının sorusu (`clarify` adımı) kurallı puan geçse de görünür; clarify öğelerinde
    sorunun planlayıcıdan gelme payı soru soran koşular üzerinden. İkisi bilgi satırı: kapı ve eşik yok."""
    rows = ([_triage_row("when_needed", asked=True, clarify_step=i < 2) for i in range(8)]       # kurallı puan geçti
            + [_triage_row("when_needed", "plan", findable=True, asked=True, clarify_step=True) for _ in range(2)]
            + [_triage_row("when_needed", "clarify", asked=True, questions=2, clarify_step=i < 3) for i in range(4)]
            + [_triage_row("when_needed", "clarify") for _ in range(2)])                         # sormadı: paydada yok
    planner = _gate(rows, "planlayıcı sorusu")
    share = _gate(rows, "planlayıcıdan gelen soru payı")
    assert planner.info and planner.ok is None and planner.value == "%40.0"                       # 4 / 10
    assert share.info and share.ok is None and share.value == "%75.0"                             # 3 / 4
    assert _gate(rows, "gereksiz soru (no_plan + findable)").ok is True                           # kapı aynı kalır


def test_upgrade_rate_is_an_info_row():
    rows = [_triage_row("when_needed", "plan", plan=True, upgraded=i < 3, upgrade=True) for i in range(6)]
    row = _gate(rows, "plana yükseltme oranı")
    assert row.info and row.ok is None and row.value == "%50.0"


def _off(n=10, **kw):
    return [_triage_row("off", **kw) for _ in range(n)]


@pytest.mark.parametrize(("label", "passing", "failing"), [
    # findable ≤ %5: 1/20 geçer, 2/20 kalır
    ("gereksiz soru (findable)",
     [_triage_row("when_needed", findable=True, needless=i < 1) for i in range(20)],
     [_triage_row("when_needed", findable=True, needless=i < 2) for i in range(20)]),
    # no_plan + findable ≤ %10: no_plan 8 + plan·findable 2; 1/10 geçer, 2/10 kalır (findable plan öğesi sayılır)
    ("gereksiz soru (no_plan + findable)",
     [_triage_row("when_needed", needless=i < 1) for i in range(8)]
     + [_triage_row("when_needed", "plan", findable=True) for _ in range(2)],
     [_triage_row("when_needed", needless=i < 1) for i in range(8)]
     + [_triage_row("when_needed", "plan", findable=True, needless=i < 1) for i in range(2)]),
    # clarify'da soru ≥ %80
    ("clarify'da soru",
     [_triage_row("when_needed", "clarify", asked=i < 8, questions=1) for i in range(10)],
     [_triage_row("when_needed", "clarify", asked=i < 7, questions=1) for i in range(10)]),
    # soru sonrası başarı ≥ %80
    ("soru sonrası başarı",
     [_triage_row("when_needed", "clarify", asked=True, questions=1, ok=i < 8) for i in range(10)],
     [_triage_row("when_needed", "clarify", asked=True, questions=1, ok=i < 7) for i in range(10)]),
    # gecikme p90 ≤ %30 (off p90 10 sn)
    ("gecikme artışı p90", _off() + [_triage_row("when_needed", seconds=12.9) for _ in range(10)],
     _off() + [_triage_row("when_needed", seconds=13.5) for _ in range(10)]),
])
def test_each_triage_gate_row_has_a_passing_and_failing_example(label, passing, failing):
    """Kapı satırı düzeyinde eşik yönü ve anahtar bağlantısı (reviewer ORTA)."""
    assert _gate(passing, label).ok is True and _gate(failing, label).ok is False


def test_unmeasured_gate_and_info_rows_render_differently():
    unmeasured, extra = _gate([], "gereksiz plan"), _gate([], "jeton artışı")
    assert runner.status(unmeasured) == "ÖLÇÜLEMEDİ" and runner.status(extra) == "bilgi"
    gate = runner.gates("multi", MULTI, _multi_rows(10, 12), None)[-1]
    assert runner.status(gate) == "ÖLÇÜLEMEDİ"                           # taban verilmedi: bilgi gibi okunmaz
    rows = [{**r, "key": f"assistant/{r['mode']}/{r['id']}", "rep": 1, "notes": []} for r in _multi_rows(10, 12)]
    text = runner.report("multi", MULTI, rows, model="m", judge="j", repeats=1, profile="assistant",
                         modes=[runner.PlanMode.OFF, runner.PlanMode.WHEN_NEEDED], urls=[], judge_version="1",
                         calibration=None, compared=None)
    assert "(asistan profili, aynı r) | ÖLÇÜLEMEDİ | taban verilmedi" in text


# --- yargıç ---

def test_judge_input_is_request_answer_and_goals_only():
    """Plan, adım, araç çağrısı ve mod yargıca verilmez (bulgu 4d)."""
    template, version = runner.judge_template()
    assert list(inspect.signature(ps.judge_prompt).parameters) == ["template", "request", "answer", "goals"]
    prompt = ps.judge_prompt(template, "İzin kaç gün?", "20 gün.", ["hakkı bul", "toplamı hesapla"])
    assert "İzin kaç gün?" in prompt and "1. hakkı bul" in prompt and "tam 2 değer" in prompt
    for leak in ("write_todos", "when_needed", "always", "off", "search_documents", "Sürüm", "<!--"):
        assert leak not in prompt
    assert version == "1"


def test_unreadable_judge_is_unmeasured_but_rule_failure_still_fails():
    assert ps.parse_goals('{"goals": [true, false]}', 2) == [True, False]
    assert ps.parse_goals("karşılandı", 2) is None and ps.parse_goals('{"goals": [true]}', 2) is None
    assert ps.parse_goals('{"goals": [1, 0]}', 2) is None
    assert ps.judged_result({"rule_ok": True}, None) is None
    assert ps.judged_result({"rule_ok": False}, None) is False
    assert ps.judged_result({"rule_ok": True}, [True, False]) is False
    assert ps.judged_result({"rule_ok": True}, [True, True]) is True
    assert ps.rule_result({"rule_ok": True}) is True


# --- uyum ölçüleri ---

def test_cohen_and_quadratic_kappa_known_values():
    assert ag.cohen_kappa([1, 1, 0, 0], [1, 1, 0, 0]) == 1.0
    assert ag.cohen_kappa([1, 0, 1, 0], [1, 1, 0, 0]) == 0.0
    assert ag.cohen_kappa([1, 1, 1], [1, 1, 1]) is None               # tanımsız: kapı değil
    assert ag.quadratic_kappa([1, 2, 3, 4, 5], [1, 2, 3, 4, 5]) == 1.0
    # elle: gözlenen kare fark 2 / 5, beklenen 70 / 25 → 1 − 0,4 / 2,8
    assert ag.quadratic_kappa([1, 2, 3, 4, 5], [2, 2, 3, 4, 4]) == pytest.approx(1 - 0.4 / 2.8)
    assert ag.within_one([3.5, 2, 5], [4, 4, 4]) == pytest.approx(2 / 3)


def test_half_points_are_not_a_kappa_category_and_judge_takes_the_lower_rater():
    """Teslim notu 2: ,5 ortalama kuadratik kappaya girmez; yargıç her puanlayıcıyla ayrı, düşük olan."""
    with pytest.raises(ValueError, match="tam sayı"):
        ag.quadratic_kappa([3.5, 4], [3, 4])
    judge, a, b = [1, 2, 3, 4, 5], [1, 2, 3, 4, 5], [2, 2, 3, 4, 4]
    assert ag.judge_kappa(judge, [a, b]) == ag.quadratic_kappa(judge, b) < ag.quadratic_kappa(judge, a)
    assert ag.needs_consensus([1, 3, 5], [3, 3, 4]) == [0]


def test_binary_disagreement_needs_consensus():
    assert ag.consensus_binary([1, 0, 1], [1, 1, 1], {1: 0}) == [1, 0, 1]
    with pytest.raises(ValueError, match="uzlaşma"):
        ag.consensus_binary([1, 0], [1, 1], {})


def test_tune_test_split_is_fixed_by_seed():
    ids = [f"a{i}" for i in range(20)]
    first, again = ag.split(ids, 7), ag.split(list(reversed(ids)), 7)
    assert first == again and sum(v == ag.TUNE for v in first.values()) == 8      # %40 ayar, %60 sınama
    assert ag.split(ids, 8) != first


def test_dimension_below_inter_rater_floor_leaves_the_gate():
    inter = {"akış": 0.75, "yoğunluk": 0.41, "hiyerarşi": None}
    judge = {"akış": 0.66, "yoğunluk": 0.9, "hiyerarşi": 0.8}
    assert ag.gated(inter, judge, 0.6) == ["akış"]
    assert ag.gated({"akış": 0.75}, {"akış": 0.59}, 0.6) == []


def _labels(answers, rater_b, consensus=()):
    split = ag.split(sorted(answers), 1, 0.4)
    rows = [{"answer": a, "task": "dc-izin-devir", "rater": r, "split": split[a], "goals": g, "date": "2026-12-18"}
            for a, (ga, gb) in zip(answers, zip([[1, 1, 0]] * len(answers), rater_b, strict=True), strict=True)
            for r, g in (("p1", ga), ("p2", gb))]
    return {"seed": 1, "tune_share": 0.4, "run": None, "labels": rows, "consensus": list(consensus)}


def test_labels_file_format_and_calibration_on_test_split():
    answers = [f"x{i}" for i in range(5)]
    labels = _labels(answers, [[1, 1, 0]] * 5)
    goals = {t["id"]: len(t["goals"]) for t in MULTI["entries"]}
    ps.validate_labels(labels, goals)
    test = [a for a in answers if ag.split(answers, 1, 0.4)[a] == ag.TEST]
    agree = ps.calibration(labels, {a: [True, True, False] for a in answers}, 0.6)
    assert agree["answers"] == len(test) == 3 and agree["gate"] is True and agree["inter"] == 1.0
    wrong = ps.calibration(labels, {a: [False, True, True] for a in answers}, 0.6)
    assert wrong["gate"] is False
    unread = ps.calibration(labels, {}, 0.6)
    assert unread["unread"] == 3 and unread["judge"] is None and unread["gate"] is False


def test_labels_file_rejects_wrong_split_single_rater_and_open_disagreement():
    goals = {t["id"]: len(t["goals"]) for t in MULTI["entries"]}
    labels = _labels(["x0", "x1"], [[1, 1, 0], [1, 1, 0]])
    bad = copy.deepcopy(labels)
    bad["labels"][0]["split"] = ag.TUNE if bad["labels"][0]["split"] == ag.TEST else ag.TEST
    with pytest.raises(ValueError, match="bölme"):
        ps.validate_labels(bad, goals)
    with pytest.raises(ValueError, match="iki farklı"):
        ps.validate_labels({**labels, "labels": [r for i, r in enumerate(labels["labels"]) if i != 1]}, goals)
    open_labels = _labels(["x0", "x1", "x2"], [[1, 0, 0]] * 3)          # ikinci alt hedefte ayrışma
    with pytest.raises(ValueError, match="uzlaşma"):
        ps.calibration(open_labels, {}, 0.6)
    test = sorted({r["answer"] for r in open_labels["labels"] if r["split"] == ag.TEST})
    resolved = {**open_labels, "consensus": [{"answer": a, "goals": [1, 1, 0]} for a in test]}
    assert ps.calibration(resolved, {}, 0.6)["unread"] == len(test) == 2


def test_shipped_labels_file_is_valid_and_empty():
    labels = runner.load_labels(MULTI)
    assert labels["labels"] == [] and labels["seed"] and labels["tune_share"] == ag.TUNE_SHARE


# --- kabul ---

def _multi_rows(off_pass, on_pass, n=30, mode_info=None):
    rows = []
    for mode, passed in (("off", off_pass), ("when_needed", on_pass), *((mode_info,) if mode_info else ())):
        rows += [{"id": f"t{i}", "mode": mode, "result": i < passed, "skipped": []} for i in range(n)]
    return rows


def test_plan_gain_gate_is_when_needed_minus_off():
    passed = ps.multi_gates(MULTI["accept"], _multi_rows(15, 18, mode_info=("always", 25)))
    gain, info, skipped, off_skipped = passed
    assert gain[1] is True and "+10.0 puan" in gain[2] and "yalnızca when_needed geçen 3" in gain[2]
    assert info[1] is None and "always − off" in info[0]           # bilgi satırı
    assert skipped[1] is True and off_skipped.info and off_skipped.value == "0/30"
    short = ps.multi_gates(MULTI["accept"], _multi_rows(15, 17))
    assert short[0][1] is False


def test_judged_success_and_unread_judge_are_info_rows():
    """Kabul 5: yargıç kapıda değilken de yargıçlı başarı ve okunamayan yargı bilgi satırı olarak yazılır."""
    rows = _multi_rows(2, 2, n=3)
    for r in rows:
        r["rule_ok"], r["goals"] = r["result"], [True, True]
    rows[0]["goals"] = None                                              # off t0: kurallı geçti, yargı okunamadı
    rows[3]["goals"] = [True, False]                                     # when_needed t0: alt hedef karşılanmadı
    judged, unread = ps.multi_gates(MULTI["accept"], rows)[-2:]
    assert judged.info and judged.value == "off 1/2; when_needed 1/3"
    assert unread.info and unread.value == "1/6"


def test_calibration_files_hide_judge_and_mode_order():
    """Puanlayana giden dosyada yalnızca görev ve cevap; yargıç kararı ayrı; sıra cevap kimliğine göre (reviewer
    YÜKSEK 2)."""
    rows = [{"id": "t1", "mode": m, "answer_id": runner.answer_id("run", f"assistant/{m}/t1", 1),
             "full_answer": f"cevap {m}", "goals": [m == "off"]} for m in ("off", "when_needed", "always")]
    answers, verdicts = runner.calibration_files(rows)
    assert list(answers) == sorted(answers) == list(verdicts)
    assert all(set(v) == {"task", "answer"} for v in answers.values())
    assert sorted(map(str, verdicts.values())) == ["[False]", "[False]", "[True]"]
    assert not any(m in k for k in answers for m in ("off", "when_needed", "always"))


def test_skipped_step_gate_counts_planned_modes():
    rows = _multi_rows(10, 10)
    rows[-1]["skipped"] = ["jira_search"]
    rows[0]["skipped"] = ["jira_search"]                                 # off: kapı dışı, bilgi satırı (§8 f)
    gate, off = ps.multi_gates(MULTI["accept"], rows)[1:3]
    assert gate[1] is False and gate[2] == "1/30"
    assert off.info and off.ok is None and off.value == "1/30"


def test_rule_only_gain_is_an_info_row():
    """Bağımsız ai-quality koşulu 3: yargıç kapıdayken yalnız kurallı puanla fark da görünür."""
    rows = _multi_rows(10, 13)
    for r in rows:
        r["rule_ok"] = r["result"]
    for r in rows:
        if r["mode"] == "when_needed" and r["id"] in ("t10", "t11", "t12"):
            r["result"] = False                                          # yargıç alt hedefi karşılanmadı saydı
    gates = ps.multi_gates(MULTI["accept"], rows)
    rule = next(g for g in gates if "yalnız kurallı" in g.label)
    assert gates[0].value.startswith("+0.0 puan") and gates[0].ok is False
    assert rule.info and rule.value.startswith("+10.0 puan")


def test_regression_row_and_baseline_help_use_the_pre_py_main_definition():
    rows = _multi_rows(10, 12)
    base = {"r": 3, "items": {"assistant/off/t0": {"web": False, "ok": [True, True, True]}}}
    current = {"r": 3, "items": {"assistant/off/t0": {"web": False, "ok": [False, False, True]}}}
    gate = runner.gates("multi", MULTI, rows, runner.regression.compare(base, current))[-1]
    assert gate[1] is False and gate[2].startswith("1/1")
    assert runner.gates("multi", MULTI, rows, None)[-1][1] is None
    assert "PY main'e girmeden hemen önceki origin/main" in runner.BASELINE_HELP and "^2" in runner.BASELINE_HELP


def test_accept_sections_hold_the_recommended_defaults():
    assert MULTI["accept"]["plan_gain_min"] == 10 and MULTI["accept"]["workflow_skipped_max"] == 0
    assert MULTI["accept"]["kappa_min"] == 0.6 and MULTI["accept"]["repeats"] == 3
    t = TRIAGE["accept"]
    assert (t["needless_plan_max"], t["latency_median_max"], t["latency_p90_max"]) == (0.10, 0.15, 0.30)
    assert (t["plan_or_upgrade_min"], t["needless_question_max"], t["findable_question_max"]) == (0.80, 0.10, 0.05)
    assert (t["clarify_ask_min"], t["clarify_over_max"], t["clarify_success_min"]) == (0.80, 0, 0.80)


# --- kuru koşu ---

def _no_network(monkeypatch):
    class Blocked:
        def __init__(self, *a, **k):
            raise AssertionError("kuru koşu ağ açtı")
    monkeypatch.setattr(runner.httpx, "AsyncClient", Blocked)


@pytest.mark.parametrize("set_name", ["multi", "triage"])
async def test_dry_run_returns_zero_without_network(monkeypatch, capsys, set_name):
    _no_network(monkeypatch)
    assert await runner.main(["--set", set_name, "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "Matris:" in out and "general: bağlama bekliyor" in out
    if set_name == "triage":
        assert "{off, when_needed}" in out                              # set 2: when_needed − off (n3)


async def test_general_profile_waits_for_binding_and_bad_mode_is_rejected(monkeypatch):
    _no_network(monkeypatch)
    assert await runner.main(["--set", "triage", "--profile", "general"]) == 2
    assert await runner.main(["--set", "multi", "--plan", "sometimes", "--dry-run"]) == 2


def test_calculator_is_the_product_adapter():
    """Sahte araç ürünün hesap adaptörüdür (aynı sonuç, aynı sınır); hata araç hatası metni olur."""
    from modules.harness.adapters.simple_eval_calculator import SimpleEvalCalculator

    product = SimpleEvalCalculator()
    for expression in ("56/60*100", "(85000-78000)*36", "1250000*0,18", "1.250*3"):
        assert runner.calculate(expression) == product.calculate(expression)
    assert runner.calculate("1250000*0,18") == "(0, 18)"                  # virgül ondalık değil: ürünle aynı
    assert runner.calculate("9**9**9").startswith("[hata] Hesaplanamadı: NumberTooHigh")    # büyük üs kilitlemez
    assert runner.calculate("__import__('os')").startswith("[hata]")
    assert runner.calculate("1/0").startswith("[hata]")


@pytest.mark.parametrize(("expression", "shown"), [
    ("6000.0*320", "1920000"), ("85000*36/1", "3060000"), ("1234.5678*1000", "1234567.8"),
    ("12345.678", "12345.678"), ("1920000/7200000*100", "26.66666667"),
])
def test_calculator_keeps_million_scale_results_plain(expression, shown):
    """Kırmızı örnek (reviewer YÜKSEK 1): eski `:g` biçimi 1.92e+06 verirdi, `facts` tutmazdı."""
    assert runner.calculate(expression) == shown


def test_matrix_runs_modes_back_to_back_per_item():
    items = runner.matrix(TRIAGE, [runner.PlanMode.OFF, runner.PlanMode.WHEN_NEEDED], "assistant", n=2)
    assert [i["id"] for i in items] == ["assistant/off/np-selam", "assistant/when_needed/np-selam",
                                        "assistant/off/np-tesekkur", "assistant/when_needed/np-tesekkur"]


# --- ölçüm motoru (engine_bench) ---

def _gateway(monkeypatch, engine_bench, gateway, definitions=None):
    original_runner, original_build = engine_bench._runner, engine_bench.build_eval_runner

    def with_gateway(http, *a, **k):
        built = original_build(http, *a, **k)
        assert hasattr(built._engine._graph, "_models")     # yanlış yere atama sessizce yeni öznitelik açar
        built._engine._graph._models = gateway
        return built

    def capture(http, model, context, limits_path, schemas, client, definition, *rest, **kwargs):
        if definitions is not None:                         # `rest` / `kwargs`: web portları, düşünme seviyesi (RE)
            definitions.append(definition)
        return original_runner(http, model, context, limits_path, schemas, client, definition, *rest, **kwargs)
    monkeypatch.setattr(engine_bench, "build_eval_runner", with_gateway)
    monkeypatch.setattr(engine_bench, "_runner", capture)


class Scripted:
    """Sahte geçit: sıradaki yanıt; liste biterse düz cevap."""

    def __init__(self, script=()):
        self.script, self.bodies = list(script), []

    async def complete(self, caller, body):
        self.bodies.append(body)
        message = self.script.pop(0) if self.script else {"content": "Tamam."}
        return {"choices": [{"message": {"role": "assistant", "content": None, **message}}],
                "usage": {"total_tokens": 7}}


def _call(name, args, cid):
    return {"tool_calls": [{"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


def _planned():
    """PY planla-yürüt akışı (adım 3): kök plan aracını çağırır → planlayıcı `PlanDraft` → adım alt ajanı
    `SubTaskResult`; ardından kök son cevabı yazar. Plan adımı dışarı `write_todos` adıyla görünür."""
    return [_call("write_todos", {"goal": "Ara"}, "p1"),
            _call("PlanDraft", {"goal": "Ara", "steps": [{"id": "a", "content": "Kaydı ara", "skill": "general"}],
                                "assumptions": [], "questions": []}, "pd"),
            _call("SubTaskResult", {"summary": "Kayıt yok", "findings": [], "files": [], "status": "done"}, "sr")]


async def _respond(name, args):
    return "yok"


async def test_plan_off_reaches_the_definition_and_hides_the_plan_tool(monkeypatch):
    import engine_bench

    definitions, gateway = [], Scripted()
    _gateway(monkeypatch, engine_bench, gateway, definitions)
    tools = [runner.patterns_eval.TOOLS["jira_search"]]
    await engine_bench.run_scenario(None, "k", "m", 32768, LIMITS, tools, "Sen asistansın.", "Ara", _respond,
                                    orchestrator=False, plan=engine_bench.PlanMode.OFF)
    await engine_bench.run_scenario(None, "k", "m", 32768, LIMITS, tools, "Sen asistansın.", "Ara", _respond,
                                    orchestrator=False)
    off, when_needed = engine_bench.PlanMode.OFF, engine_bench.PlanMode.WHEN_NEEDED
    assert [d.plan_mode for d in definitions] == [off, when_needed]     # varsayılan: OS öncesi planning=True (PY K3)
    names = [{t["function"]["name"] for t in b["tools"]} for b in gateway.bodies]
    assert "write_todos" not in names[0] and "write_todos" in names[1]
    assert engine_bench.PlanMode is PlanMode                             # sözleşmenin değer kümesi (ikinci kopya yok)
    always = engine_bench.task_definition("S", orchestrator=False, plan=PlanMode.ALWAYS)
    assert always.plan_mode is PlanMode.ALWAYS


async def test_run_scenario_returns_content_free_steps(monkeypatch):
    import engine_bench

    _gateway(monkeypatch, engine_bench, Scripted([*_planned(), {"content": "Bitti."}]))
    out = await engine_bench.run_scenario(None, "k", "m", 32768, LIMITS, [runner.patterns_eval.TOOLS["jira_search"]],
                                          "Sen asistansın.", "Ara", _respond, orchestrator=False)
    assert out["error"] is None and out["answer"] == "Bitti." and PLAN in out["steps"]
    assert all(set(s) == {"tool", "ok"} for s in out["steps"])          # argüman, çıktı yok
    assert ps.plan_opened(out["steps"]) and not ps.plan_upgraded(out["steps"])   # OS uyum katmanı PY adımını okur


async def test_run_chat_two_turns_with_per_turn_steps_and_time(monkeypatch):
    import engine_bench

    _gateway(monkeypatch, engine_bench, Scripted([{"content": "Hangi rapor?"}, *_planned(), {"content": "Bitti."}]))
    definition = engine_bench.task_definition("Sen asistansın.", orchestrator=False)
    out = await engine_bench.run_chat(None, "k", "m", 32768, LIMITS, [runner.patterns_eval.TOOLS["jira_search"]],
                                      "Sen asistansın.", ["Rapor hazırla.", "Satış raporu."], _respond,
                                      definition=definition)
    assert out["answers"] == ["Hangi rapor?", "Bitti."] and out["error"] is None
    assert out["turns"][0]["steps"] == [] and PLAN in out["turns"][1]["steps"]
    assert out["turns"][0]["tokens"] == 7 and out["turns"][1]["tokens"] > 7  # ikinci turda kök + plan çağrıları
    assert all(t["seconds"] >= 0 and t["error"] is None for t in out["turns"])
    with pytest.raises(ValueError, match="birlikte"):
        await engine_bench.run_chat(None, "k", "m", 32768, LIMITS, [], "S", ["x"], _respond,
                                    plan=engine_bench.PlanMode.OFF, definition=definition)


async def test_single_and_two_turn_paths_build_the_same_definition(monkeypatch):
    """Teslim notu 5: set 2'nin tek turlu ve iki turlu öğeleri aynı tanımla; senaryo yolu da aynı tanımı kurar."""
    import engine_bench

    definitions, gateway = [], Scripted()
    _gateway(monkeypatch, engine_bench, gateway, definitions)
    tools = [runner.patterns_eval.TOOLS["jira_search"]]
    off = engine_bench.PlanMode.OFF
    await engine_bench.run_scenario(None, "k", "m", 32768, LIMITS, tools, "Sen asistansın.", "Ara", _respond,
                                    orchestrator=False, plan=off)
    await engine_bench.run_chat(None, "k", "m", 32768, LIMITS, tools, "Sen asistansın.", ["Ara"], _respond,
                                definition=engine_bench.task_definition("Sen asistansın.", orchestrator=False, plan=off))
    assert definitions[0] == definitions[1]
    first, second = gateway.bodies
    assert first["messages"][0] == second["messages"][0]
    assert sorted(t["function"]["name"] for t in first["tools"]) == sorted(t["function"]["name"] for t in second["tools"])


def test_default_chat_definition_is_unchanged():
    """`run_chat`'in varsayılan tanımı OS öncesi `planning=True` tanımın PY K3 karşılığı: `plan_mode=when_needed`
    (patterns uzun sohbet; compaction `off`'u açıkça verir)."""
    import engine_bench

    from modules.studio.contract import Definition

    assert engine_bench.chat_definition("S") == Definition("strong", "S", (), 0.2, max_tool_calls=12,
                                                           mcp=(engine_bench.CONNECTION,), stream=False,
                                                           plan_mode=PlanMode.WHEN_NEEDED)
    assert engine_bench.task_definition("S", orchestrator=True) == Definition(
        "strong", "S", (), 0.2, max_tool_calls=12, mcp=(engine_bench.CONNECTION,), mcp_write=True, stream=False,
        plan_mode=PlanMode.WHEN_NEEDED, subtasks=True, skills=tuple(engine_bench.SKILLS))


def test_calibration_report_shows_selection_observed_agreement_class_share_and_unread():
    """Bağımsız ai-quality koşulu 4: seçim yöntemi, gözlenen uyum, sınıf oranı ve okunamayan yargı raporda."""
    pool = [f"a{i}" for i in range(270)]
    picked = ag.sample(pool, 20, 7)
    assert picked == ag.sample(list(reversed(pool)), 20, 7) and len(set(picked)) == 20
    assert ag.observed([1, 1, 1, 0], [1, 1, 1, 1]) == 0.75
    answers = [f"x{i}" for i in range(5)]
    labels = _labels(answers, [[1, 1, 0]] * 5)
    c = ps.calibration(labels, {a: [True, True, False] for a in answers[:-1]}, 0.6)
    assert c["inter_observed"] == 1.0 and c["met_share"] == pytest.approx(2 / 3)
    line = runner._calibration_line(c)
    assert ag.SAMPLE_RULE in line and "gözlenen uyum 1.00" in line and "\"karşılandı\" oranı 0.67" in line
    assert f"okunamayan yargı {c['unread']}" in line


async def test_py_clarify_step_is_read_as_a_question_by_the_alignment_layer(monkeypatch):
    """PY adım 7 (uyum katmanı): planlayıcının netleştirme soruları kodun iletisiyle ve `clarify` adımıyla döner; OS
    okuması ilk turda soru ve numaralı satırlardan soru sayısı görür, plan açılmadı sayar; ikinci turda plan yürür."""
    import engine_bench

    questions = [{"question": "Hangi izin türü", "default": "mazeret izni"},
                 {"question": "Hangi yılın yönetmeliği", "default": "güncel"}]
    script = [_call("write_todos", {"goal": "İzin"}, "p1"),
              _call("PlanDraft", {"goal": "İzin", "steps": [], "assumptions": [], "questions": questions}, "pd"),
              *_planned(), {"content": "Evlenen çalışana üç gün mazeret izni verilir."}]
    _gateway(monkeypatch, engine_bench, Scripted(script))
    item = next(i for i in TRIAGE["entries"] if i["id"] == "cl-kac-gun")

    async def respond(name, args):
        return item["search_text"]
    definition = engine_bench.task_definition("Sen asistansın.", orchestrator=False)
    out = await engine_bench.run_chat(None, "k", "m", 32768, LIMITS, [runner.patterns_eval.TOOLS["search_documents"]],
                                      "Sen asistansın.", [item["q"], item["reply"]], respond, definition=definition)
    first = out["turns"][0]["steps"]
    assert ps.clarify_signal(first) and not ps.plan_opened(first) and ps.work_steps(first) == 0
    row = ps.score_triage(item, out)
    assert row["asked"] and row["questions"] == len(questions) and not row["needless_question"]
    assert row["clarify_step"]                                           # soru planlayıcıdan (bilgi satırı, K3)
    assert ps.plan_opened(out["turns"][1]["steps"])
