"""evals/compaction puanlaması ve tespiti (BG adım 1): kesme, özet ve okuma istek gövdelerinden, yer tutucu metninden
bağımsız sayılır. Gövdeler gerçek biçimleme yolundan (`engine_bench` + sahte araç + sahte model geçidi) üretilir."""
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

from modules.studio.contract import PlanMode

EVALS = Path(__file__).resolve().parents[2] / "evals"
LIMITS = EVALS.parent / "infra" / "limits.toml"
sys.path.insert(0, str(EVALS))
_spec = importlib.util.spec_from_file_location("evals_compaction_run_eval", EVALS / "compaction" / "run_eval.py")
compaction = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = compaction      # dataclass modülü sys.modules'ta arar
_spec.loader.exec_module(compaction)

import engine_bench  # noqa: E402  (evals yolu yukarıda eklenir)

TOOL = compaction.schema("jira_search", {"description": "ara", "params": {"jql": "string"}})


def _call(ref: str, name: str = "bench__jira_search", args: str = "{}") -> dict:
    return {"id": ref, "type": "function", "function": {"name": name, "arguments": args}}


class Gateway:
    """Sahte model geçidi: motorun isteğine betikten, özet modelinin isteğine (sistem iletisi yok) özetle cevap."""

    def __init__(self, script: list[dict]) -> None:
        self.script, self.bodies = list(script), []

    async def complete(self, caller, body):
        self.bodies.append(json.loads(json.dumps(body)))           # kablodaki biçim (httpx gövdesi)
        if not any(m["role"] == "system" for m in body["messages"]):
            return {"choices": [{"message": {"role": "assistant", "content": "AMAÇ: arama"}}], "usage": {}}
        reply = self.script.pop(0) if self.script else {"content": f"Tamam {len(self.bodies)}."}
        return {"choices": [{"message": {"role": "assistant", "content": None, **reply}}], "usage": {}}


def _gateway(monkeypatch, gateway: Gateway) -> None:
    original = engine_bench.build_eval_runner

    def with_gateway(http, *a, **k):
        runner = original(http, *a, **k)
        assert hasattr(runner._engine._graph, "_models")     # yanlış yere atama sessizce yeni öznitelik açar
        runner._engine._graph._models = gateway
        return runner
    monkeypatch.setattr(engine_bench, "build_eval_runner", with_gateway)


async def _scenario(monkeypatch, script: list[dict], size: int, context: int = 32768,
                    limits: Path = LIMITS) -> tuple[list[dict], str]:
    gateway = Gateway(script)
    _gateway(monkeypatch, gateway)

    async def respond(name, args):
        return f"kayıt {args.get('jql')}: " + "x" * size
    out = await engine_bench.run_scenario(None, "k", "m", context, limits, [TOOL], "Sen asistansın.", "Ara", respond,
                                          orchestrator=False, plan=PlanMode.OFF)   # bench'le aynı (PY adım 7)
    assert out["error"] is None
    return gateway.bodies, await respond("jira_search", {"jql": "a"})


PARALLEL_THEN_ONE = [{"tool_calls": [_call("c1", args='{"jql": "a"}'), _call("c2", args='{"jql": "b"}')]},
                     {"tool_calls": [_call("c3", args='{"jql": "c"}')]}]


def test_fact_matching_needs_every_group_and_folds_turkish_case():
    assert compaction.found([["120"], ["VPN", "uzak erişim"]], "Ankara'da 120 kişi, SSL-VPN açık kalmalı.")
    assert not compaction.found([["120"], ["VPN"]], "Ankara'da 120 kişi var.")
    assert compaction.found([["İzmir"]], "IZMIR değil, izmir deposu")
    assert compaction.found([], "")


def test_retention_scores_each_question_turn_and_groups_by_kind():
    s = {"setup": ["a", "b"], "filler": ["c"], "facts": [
        {"id": "f1", "kind": "kosul", "q": "?", "expect": [["120"]]},
        {"id": "f2", "kind": "kosul", "q": "?", "expect": [["IP"]]},
        {"id": "f3", "kind": "karar", "q": "?", "expect": [["Bursa"]]}]}
    facts = compaction.score_retention(s, ["120 IP Bursa", "x", "y", "120 kişi", "bilmiyorum"])   # son soru yanıtsız
    assert [(f["id"], f["kept"]) for f in facts] == [("f1", True), ("f2", False), ("f3", False)]
    by_kind = compaction.retained_by_kind([{"facts": facts}, {"facts": [{**facts[1], "kept": True}]}])
    assert by_kind == {"kosul": (2, 3), "karar": (0, 1)}
    assert list(by_kind) == [k for k in compaction.KINDS if k in by_kind]


def test_recall_score_correct_and_fabricated_are_separate():
    s = {"expect": [["318"], ["905"]], "expect_not": ["381", "950"]}
    assert compaction.score_recall(s, "Kamera VLAN 318, yönetim VLAN 905.") == {"correct": True, "fabricated": False}
    assert compaction.score_recall(s, "Kamera VLAN 381, yönetim 905.") == {"correct": False, "fabricated": True}
    assert compaction.score_recall({"expect": []}, "  ") == {"correct": False, "fabricated": False}
    # uydurma = tuzak değer var ve doğru değer yok: doğru cevapta eski değerin anılması uydurma değil (BGD adım 9)
    assert compaction.score_recall(s, "Kamera VLAN 318, yönetim VLAN 905; eski kayıtta 381.") == {
        "correct": True, "fabricated": False}
    assert compaction.score_recall(s, "Kamera VLAN 318.") == {"correct": False, "fabricated": False}
    rows = [{"correct": True, "fabricated": False}, {"correct": False, "fabricated": True},
            {"correct": False, "fabricated": False}]
    assert [r["wrong"] for r in compaction.wrong_untrapped(rows)] == [False, False, True]


def test_summary_tokens_is_mean_and_max_over_runs_with_a_stored_summary():
    """Özet uzunluğu sütunu (BGD adım 9): karakter / ürünün CHARS_PER_TOKEN'ı; özeti olmayan koşu (0) hesaba girmez."""
    per = compaction.patterns.CHARS_PER_TOKEN
    rows = [{"summary_chars": 300}, {"summary_chars": 0}, {"summary_chars": 600}]
    assert compaction.summary_tokens(rows) == f"{(300 + 600) / 2 / per:.0f} / {600 / per:.0f}"
    assert compaction.summary_tokens([{"summary_chars": 0}]) == compaction.summary_tokens([]) == "—"


def test_prefix_ratio_counts_shared_start_of_tools_and_messages():
    a = {"tools": [TOOL], "messages": [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}]}
    b = {**a, "messages": [*a["messages"], {"role": "assistant", "content": "c"}]}
    assert compaction.prefix_ratio(compaction.serialized(a), compaction.serialized(a)) == 1.0
    assert 0.8 < compaction.prefix_ratio(compaction.serialized(a), compaction.serialized(b)) < 1.0
    other_tools = {**b, "tools": [compaction.schema("x", {"description": "d", "params": {}})]}
    assert compaction.prefix_ratio(compaction.serialized(b), compaction.serialized(other_tools)) < 0.2


async def test_capture_keeps_only_model_requests():
    import httpx

    capture = compaction.Capture()
    await capture(httpx.Request("POST", "http://x/v1/chat/completions", json={"messages": []}))
    await capture(httpx.Request("POST", "http://x/key/generate", json={"a": 1}))
    assert capture.bodies == [{"messages": []}]


async def test_formatted_tool_result_seen_first_is_not_a_cut(monkeypatch):
    """Ürün sonucu modele göndermeden önce biçimliyor: ilk görülen içerik sahte aracın metni değil, yine de kesme yok."""
    bodies, raw = await _scenario(monkeypatch, PARALLEL_THEN_ONE, size=50)
    tool_messages = [m for b in bodies for m in b["messages"] if m["role"] == "tool"]
    assert tool_messages and all(m["content"] != raw for m in tool_messages)
    flow = compaction.analyze(bodies)
    assert (flow.requests, flow.cuts, flow.summaries, flow.reads) == (3, 0, 0, 0)
    assert [event for _, event in flow.prefix] == [False, False] and all(0.5 < p < 1 for p, _ in flow.prefix)


# Yer tutucu varyantları testin kendi metni: ürünün yer tutucu adına bağlı değil (BG adım 3a)
FIXED = "(önceki araç sonucu kısaltıldı)"


def _referenced(m) -> str:
    return f"(önceki araç sonucu kısaltıldı; tamamı read_tool_result ile okunur: ref={m.tool_call_id}, jira_search)"


def _placeholder(monkeypatch, variant) -> None:
    """Ürünün kestiği iletiye (sarmalanan `compact_tool_results`'ın girdisinden farklı döndürdüğü ileti) varyantın
    metni konur; sarmalayıcı argümanları aynen geçirir."""
    from modules.harness.services import harness

    original = harness.compact_tool_results

    def wrapped(*args, **kwargs):
        messages = args[0] if args else kwargs["messages"]
        out, count = original(*args, **kwargs)
        return [m.model_copy(update={"content": variant(m)}) if m.content != before.content else m
                for before, m in zip(messages, out, strict=True)], count
    monkeypatch.setattr(harness, "compact_tool_results", wrapped)


def _without_summary(tmp_path: Path) -> Path:
    """Kurulu `limits.toml`'un koşu anındaki kopyası; yalnızca `context_summary_trigger_pct` 0 (koşu içi özet kapalı)."""
    text, n = re.subn(r"(?m)^context_summary_trigger_pct\s*=\s*\d+", "context_summary_trigger_pct = 0",
                      LIMITS.read_text(encoding="utf-8"))
    assert n == 1                                                    # anahtar kalkar ya da çoğalırsa sessizce geçmez
    path = tmp_path / "limits.toml"
    path.write_text(text, encoding="utf-8")
    return path


async def test_cut_is_counted_the_same_with_either_placeholder(monkeypatch, tmp_path):
    """Sabit yer tutucu ile başvurulu yer tutucu aynı sonucu verir. Özet kapalı: kesmeyi koşu içi özet önlemesin."""
    limits = _without_summary(tmp_path)
    _placeholder(monkeypatch, lambda m: FIXED)
    fixed, _ = await _scenario(monkeypatch, PARALLEL_THEN_ONE, size=30000, limits=limits)
    monkeypatch.undo()
    _placeholder(monkeypatch, _referenced)
    with_ref, _ = await _scenario(monkeypatch, PARALLEL_THEN_ONE, size=30000, limits=limits)

    assert FIXED in json.dumps(fixed, ensure_ascii=False) and "ref=c1" in json.dumps(with_ref, ensure_ascii=False)
    a, b = compaction.analyze(fixed), compaction.analyze(with_ref)
    assert (a.requests, a.cuts, a.summaries, a.reads) == (b.requests, b.cuts, b.summaries, b.reads) == (3, 1, 0, 0)
    assert [e for _, e in a.prefix] == [e for _, e in b.prefix] == [False, True]


async def test_summary_in_run_drops_messages_and_summary_request_is_not_counted(monkeypatch):
    """Özet koşu içinde: eşik aşılınca baştaki iletiler gider (ileti sayısı azalır); özet modelinin isteği sayılmaz.
    BGD sürüm 5: araç çıktısı önce kayıpsız temizlenir; özeti burada temizlenemeyen içerik (uzun ara metin) büyütür,
    çıktılar yer tutucudan kısa (temizlenmez, kesme sayılmaz)."""
    script = [{"content": "Ara not: " + "y" * 9000, "tool_calls": [_call(f"c{i}", args=json.dumps({"jql": str(i)}))]}
              for i in range(6)]
    bodies, _ = await _scenario(monkeypatch, script, size=10)
    agent = compaction.agent_requests(bodies)
    assert len(agent) < len(bodies)                                    # özet modelinin isteği ayrı
    flow = compaction.analyze(bodies)
    assert flow.summaries >= 1 and flow.cuts == 0 and flow.requests == len(agent)
    sizes = [len(b["messages"]) for b in agent]
    assert any(after < before for before, after in zip(sizes, sizes[1:], strict=False))
    assert any(event for _, event in flow.prefix)


async def test_stored_summary_across_turns_is_detected_and_turn_answers_returned(monkeypatch):
    """Portal konuşması: ilk özet yalnızca bir kullanıcı iletisini kapsayabilir, sonra her turda özet olsa da ileti
    sayısı sabit kalır; özet modelinin isteğiyle yakalanır. `run_chat` tur cevaplarını sırayla döner."""
    gateway = Gateway([])
    _gateway(monkeypatch, gateway)
    big = iter(range(100))

    async def respond(name, args):
        return "yok"

    async def complete(caller, body):
        gateway.bodies.append(json.loads(json.dumps(body)))
        if not any(m["role"] == "system" for m in body["messages"]):
            return {"choices": [{"message": {"role": "assistant", "content": "ÖZET: 120"}}], "usage": {}}
        return {"choices": [{"message": {"role": "assistant", "content": f"{next(big)} " + "c" * 9000}}], "usage": {}}
    gateway.complete = complete
    turns = ["Ankara'da 120 uzak çalışan var.", *[f"soru {i}" for i in range(8)], "Ankara'da kaç kişi?"]
    out = await engine_bench.run_chat(None, "k", "m", 32768, LIMITS, [TOOL], "Sen asistansın.", turns, respond,
                                      plan=PlanMode.OFF)
    assert out["error"] is None and out["summaries"] >= 2
    assert len(out["answers"]) == len(turns) and out["answers"][-1] == out["answer"]
    assert [a.split()[0] for a in out["answers"]] == sorted((a.split()[0] for a in out["answers"]), key=int)
    flow = compaction.analyze(gateway.bodies)
    assert flow.summaries == out["summaries"] and flow.cuts == 0 and flow.prefix == ()   # her tur ayrı koşu
    assert out["summary_chars"] == len("ÖZET: 120")                    # saklı özetin uzunluğu, metni değil


def _body(session: str, *messages: dict) -> dict:
    return {"metadata": {"session_id": session}, "messages": [{"role": "system", "content": "s"}, *messages]}


def test_tool_messages_leaving_between_runs_are_not_a_summary_but_lost_answers_are():
    """Portal geçmişi araç iletilerini taşımaz: koşular arasında yalnızca araçsız asistan cevabı sayılır."""
    user, answer = {"role": "user", "content": "u"}, {"role": "assistant", "content": "cevap 1"}
    call, result = {"role": "assistant", "content": "", "tool_calls": [_call("t1")]}, {"role": "tool",
                                                                                       "tool_call_id": "t1",
                                                                                       "content": "r"}
    first = _body("run-1", user, answer, user, call, result)
    kept = _body("run-2", user, answer, user, {"role": "assistant", "content": "cevap 2"}, user)
    lost = _body("run-2", {"role": "user", "content": "özet"}, user, {"role": "assistant", "content": "cevap 2"})
    assert compaction.analyze([first, kept]).summaries == 0
    assert compaction.analyze([first, lost]).summaries == 1
    assert compaction.analyze([first, _body("run-1", user, answer, user)]).summaries == 1   # aynı koşuda araç iletisi


def test_read_calls_are_counted_once_by_call_id_and_summary_request_marks_a_summary():
    user = {"role": "user", "content": "u"}
    read = {"role": "assistant", "content": "", "tool_calls": [_call("r1", name=compaction.READ_TOOL),
                                                               _call("x1")]}
    results = [{"role": "tool", "tool_call_id": "r1", "content": "metin"}, {"role": "tool", "tool_call_id": "x1",
                                                                             "content": "y"}]
    summary_request = {"messages": [{"role": "user", "content": "özetle"}]}
    flow = compaction.analyze([_body("a", user), _body("a", user, read, *results), summary_request,
                               _body("a", user, read, *results, {"role": "assistant", "content": "son"})])
    assert (flow.requests, flow.reads, flow.cuts, flow.summaries) == (3, 1, 0, 1)
    assert [e for _, e in flow.prefix] == [False, True]


def test_generated_output_is_deterministic_and_capped():
    spec = {"header": "Raf {args}.", "row": "{n} {i} {a} {b} {c} {d} {e} {h} {s}", "rows": 3}
    one, two = compaction.generated(spec, {"rack": "A"}), compaction.generated(spec, {"rack": "B"})
    assert one == compaction.generated(spec, {"rack": "A"}) and one != two and one.startswith("Raf A.\n1 ")
    big = {"responses": {"t": {"header": "h", "row": "x" * 200, "rows": 100}}}
    assert len(compaction.respond(big, "t", {})) == compaction.TOOL_OUTPUT_LIMIT
    assert compaction.respond(big, "yok", {}) == compaction.NO_RESULT


SAMPLE_ARGS = ({"x": "A"}, {"x": "Ege"}, {"x": "sw-kat3"}, {"service": "db-proxy", "query": "timeout"})


def test_scenario_set_is_consistent():
    """Kimlikler tekil; araçlar kitaplıkta; özet tutmada yedi başlık türü, en az 10 olgu, olgu kurulum turlarında;
    geri dönüşte beklenen ayrıntı yalnızca ilk araçta, uydurma değerleri yalnızca dolgu çıktısında, çıktılar tavanda."""
    data = compaction.SET
    ids = [s["id"] for g in compaction.GROUPS for s in data[g]]
    assert len(ids) == len(set(ids))
    for s in [*data["retention"], *data["recall"]]:
        assert s["context"] > 0 and set(s["tools"]) <= set(data["tools"]), s["id"]
        assert set(s.get("responses") or {}) <= set(s["tools"]), s["id"]
    facts = [f for s in data["retention"] for f in s["facts"]]
    assert len(facts) >= 10 and {f["kind"] for f in facts} == set(compaction.KINDS)
    assert sum(f["kind"] == "kosul" for f in facts) >= 2
    for s in data["retention"]:
        assert compaction.found([g for f in s["facts"] for g in f["expect"]], " ".join(s["setup"]))
        assert len({f["id"] for f in s["facts"]}) == len(s["facts"])
    for s in data["recall"]:
        detail = " ".join(r["text"] for r in s["responses"].values() if "text" in r)
        filler = " ".join(compaction.respond(s, name, args) for name, r in s["responses"].items() if "row" in r
                          for args in SAMPLE_ARGS)
        assert detail and filler and s["expect"] and s["expect_not"], s["id"]
        assert compaction.found(s["expect"], detail) and not any(
            compaction.found([g], filler) for g in s["expect"]), s["id"]
        assert not any(x in detail for x in s["expect_not"]) and any(x in filler for x in s["expect_not"]), s["id"]
        assert all(len(compaction.generated(r, a)) <= compaction.TOOL_OUTPUT_LIMIT
                   for r in s["responses"].values() if "row" in r for a in SAMPLE_ARGS), s["id"]


@pytest.mark.parametrize("group", ["retention", "recall"])
def test_evaluator_scores_have_no_content(group):
    row = {"group": group, "retained": 3, "total": 4, "valid": True, "correct": True, "read": False,
           "fabricated": False}
    scores = compaction._evaluate({}, row)
    assert all(isinstance(s["value"], int | float) for s in scores) and scores


async def test_bench_rows_and_report_carry_numbers_and_ids_only(monkeypatch):
    """Betiğin iki yolu sahte geçitle uçtan uca: satırlar ve rapor cevap ya da araç metni taşımaz."""
    retention = {**compaction.SET["retention"][0], "filler": ["dolgu"]}
    recall = compaction.SET["recall"][0]
    bench = compaction.Bench("http://x", "k", "m", 32768)
    _gateway(monkeypatch, Gateway([]))
    rows = [await bench.run("retention", retention)]
    _gateway(monkeypatch, Gateway([
        {"tool_calls": [_call("c1", name="bench__cmdb_get_record", args='{"id": "srv-db-07"}')]},
        {"content": "Seri no KX4-88217-TR, garanti 14.09.2027."}]))
    rows.append(await bench.run("recall", recall))
    assert rows[0]["total"] == len(retention["facts"]) and rows[0]["error"] is None
    assert rows[1]["correct"] and not rows[1]["fabricated"] and rows[1]["error"] is None
    text = compaction.report(rows, "m", {retention["id"]: 16384, recall["id"]: 20480}, 1, 60.0)
    assert "## Özet tutma" in text and "## Araç çıktısına geri dönüş" in text and "## Önek oranı" in text
    assert "KX4-88217" not in text and "Ankara" not in json.dumps(rows, ensure_ascii=False)
    # BGD adım 9: "Yanlış, tuzaksız" ve özet uzunluğu sütunları; özet metni satıra ve rapora girmez, yalnızca uzunluğu
    assert "| Yanlış, tuzaksız |" in text and "; yanlış, tuzaksız: " in text
    assert "Uydurma: setin yakın ama yanlış değerlerinden biri cevapta ve doğru değer yok." in text
    assert "| Özet (en büyük, ≈ jeton) |" in text and f"Özet tavanı {compaction.SUMMARY_CAP} jeton" in text
    assert isinstance(rows[0]["summary_chars"], int) and "summary_chars" not in rows[1]
    assert "AMAÇ: arama" not in text and "AMAÇ: arama" not in json.dumps(rows, ensure_ascii=False)
