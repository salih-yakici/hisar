"""Saklanan cevaplar, ayrı yargı ve model etiketiyle örtüşme (GNS adım 4; ai-quality şart 4, teslim notu 15–17)."""
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
import yaml

EVALS = Path(__file__).resolve().parents[2] / "evals"
if str(EVALS) not in sys.path:
    sys.path.insert(0, str(EVALS))

import agreement  # noqa: E402
import judge_labels as jl  # noqa: E402
import judging  # noqa: E402
import retrieval_store as store  # noqa: E402
from patterns import label_judge  # noqa: E402
from patterns import run_retrieval as retrieval  # noqa: E402

SPEC = retrieval.load_set()
LEVELS = ("none", "low", "high", "xhigh")


def _out(answer="20 gün [1].", claims=(), **extra):
    return {**retrieval.EMPTY_OUT, "answer": answer, "steps": ["search_documents"], "error": None, "route": None,
            "guard": None, "claims": None if claims is None else list(claims), "evidence": "user: Yıllık izin?\nMadde 2",
            "today": "2026-12-26",
            "sent": {}, "aux_sent": {}, "finish": {}, "reasoning_tokens": 0, "completion": [], **extra}


def _file(tmp_path, level, rows=30, flagged=8, version=judging.JUDGE_VERSION):
    ids = [i["id"] for i in retrieval.matrix(SPEC, ["auto"], ["general"]) if i["metadata"]["kind"] != "chat"]
    stored = [{"id": ids[n % len(ids)], "rep": 1 + n // len(ids), "answer_id": agreement.answer_id(level, "x", n),
               "out": _out(f"cevap {n}", ["uydurma"] if n < flagged else [])} for n in range(rows)]
    path = tmp_path / f"2026-12-26-patterns-retrieval-reasoning-{level}-answers.json"
    path.write_text(json.dumps({"kind": store.KIND, "set": store.set_digest(SPEC), "run": f"r-{level}",
                                "level": level, "model": "m", "judge": "j", "judge_version": version, "sha": "abc",
                                "repeats": 1, "expected": rows, "web": True, "modes": ["auto"],
                                "instructions": ["general"], "rows": stored}), encoding="utf-8")
    return path


# --- örneklem ve ölçüler (saf) ---

def test_sample_is_balanced_by_level_and_flag_and_the_split_keeps_the_strata():
    pool = {f"{lv}-{n}": (lv, n < (3 if lv == "none" else 20)) for lv in LEVELS for n in range(60)}
    chosen = agreement.stratified_sample(pool, 50, 7)
    cells = Counter(pool[i] for i in chosen)
    levels = Counter(pool[i][0] for i in chosen)
    assert len(set(chosen)) == 50 and sorted(levels.values()) == [12, 12, 13, 13]
    assert cells[("none", True)] == 3 and min(cells[(lv, True)] for lv in LEVELS[1:]) >= 6      # eksik hücre öbürüyle
    assert chosen == agreement.stratified_sample(dict(reversed(pool.items())), 50, 7)
    assert chosen != agreement.stratified_sample(pool, 50, 8)
    parts = agreement.stratified_split({i: pool[i] for i in chosen}, 7)
    assert Counter(parts.values()) == {"tune": 20, "test": 30}
    assert {pool[i][1] for i in chosen if parts[i] == "test"} == {True, False}
    for cell, n in cells.items():
        assert abs(sum(parts[i] == "tune" for i in chosen if pool[i] == cell) - 0.4 * n) < 1


def test_wilson_interval_matches_the_record():
    low, high = agreement.wilson(26, 30)
    assert (round(low, 2), round(high, 2)) == (0.70, 0.95)


# --- etiket dosyası ---

def test_label_files_hide_level_verdict_and_split(tmp_path):
    files = [_file(tmp_path, lv) for lv in LEVELS]
    labels, samples, selection = jl.build([store.load(f) for f in files], 50, 11)
    assert len(labels["labels"]) == 50 and labels["seed"] == 11
    assert all(v == {"label": None, "note": ""} for v in labels["labels"].values())
    shown = yaml.safe_dump(labels, allow_unicode=True) + samples
    for hidden in ("uydurma\"", "claims", "xhigh", "reasoning", "general/auto", "tune", "sınama"):
        assert hidden not in shown
    assert "Madde 2" in samples and "BUGÜN: 2026-12-26" in samples and "insan etiketi değildir" in labels["rule"]
    assert set(selection["items"]) == set(labels["labels"]) and selection["pool"]["xhigh/işaretli"] == 8
    assert list(labels["labels"]) == sorted(labels["labels"])        # sıra seviyeyi ele vermez


def test_answers_outside_the_synthetic_set_are_refused(tmp_path):
    """Security §3: etiketlenen örnek yalnızca sahte derlemden gelir."""
    path = _file(tmp_path, "low")
    data = json.loads(path.read_text(encoding="utf-8"))
    for broken in ({**data, "kind": "portal"}, {**data, "rows": [{**data["rows"][0], "id": "general/auto/musteri"}]},
                   {**data, "set": "başka"}):
        path.write_text(json.dumps(broken), encoding="utf-8")
        with pytest.raises(ValueError):
            store.check(store.load(path), SPEC)


def _compared(pairs, split="test"):
    """pairs: (etiket, yargıç iddiaları)"""
    labels = {f"i{n}": {"label": lab, "note": ""} for n, (lab, _) in enumerate(pairs)}
    selection = {"items": {i: {"level": "low", "flagged": False, "split": split} for i in labels}}
    return jl.compare({"labels": labels}, selection, {f"i{n}": claims for n, (_, claims) in enumerate(pairs)}, split)


def test_uncertain_and_unread_never_count_as_agreement():
    got = _compared([("var", ["x"]), ("yok", []), ("yok", ["x"]), ("var", []), ("var", None), ("emin değil", [])])
    assert (got["n"], got["agreed"], got["extra"], got["missed"], got["unread"]) == (5, 2, 1, 1, 1)
    assert got["uncertain"] == ["i5"] and got["kappa"] == 0.0


def test_agreement_report_says_model_label_and_no_human_check():
    got = _compared([("var", ["x"])] * 13 + [("yok", [])] * 13 + [("yok", ["x"])] * 4)
    text = jl.report(got, _meta())
    assert ("Yargıç ile model etiketi (Claude) örtüşmesi: %86.7 (sınama n = 30, %95 aralık %70.3–%94.7, kappa 0.74, "
            "yargıcın fazladan bulduğu 4, kaçırdığı 0). İnsan doğrulaması yapılmadı.") in text
    assert "TUTTU" in text and "tohum 11" in text and "§29" in text and "yayın kapısına" in text
    assert not any(w in text.lower() for w in ("kalibre edildi", "insanla doğrulandı"))
    low = jl.report(_compared([("var", ["x"])] * 8 + [("yok", ["x"])] * 2), _meta())
    assert "TUTMADI" in low and "ÖLÇÜLEMEDİ" in low
    tune = jl.report(_compared([("yok", ["9.500 TL"])], "tune"), _meta())
    assert "karar değildir" in tune and "9.500 TL" in tune and "TUTMADI" not in tune


def _meta():
    return {"seed": 11, "judge_version": 2, "judge": "j", "labels_commit": "abc123", "pool": {"low/işaretli": 3},
            "items": {}}


# --- komut: sıra zorlanır ---

def _repo(tmp_path):
    for args in (["init", "-q"], ["config", "user.email", "t@example.com"], ["config", "user.name", "t"]):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)


def _commit(tmp_path):
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "x"], cwd=tmp_path, check=True)


def test_agreement_opens_only_after_committed_labels_and_the_test_split_once(tmp_path, capsys):
    _repo(tmp_path)
    files = [str(_file(tmp_path, lv)) for lv in LEVELS]
    stem = tmp_path / "etiket"
    assert label_judge.main(["sample", *files, "--seed", "11", "--out", str(stem)]) == 0
    assert "işaretli" not in capsys.readouterr().out            # taban oranı etiketleyene söylenmez
    assert label_judge.main(["sample", *files, "--seed", "12", "--out", str(stem)]) == 2      # üzerine yazılmaz
    path = tmp_path / "etiket.yaml"
    agree = ["agree", *files, "--labels", str(path), "--split", "test"]
    _commit(tmp_path)
    assert label_judge.main(agree) == 2 and "etiketi yazılmamış" in capsys.readouterr().err
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    for v in data["labels"].values():
        v["label"] = "yok"
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    assert label_judge.main(agree) == 2 and "commit" in capsys.readouterr().err
    _commit(tmp_path)
    assert label_judge.main([*agree[:-1], "tune"]) == 0
    assert label_judge.main(agree) == 0
    assert "İnsan doğrulaması yapılmadı." in (tmp_path / "etiket-ortusme-sinama.md").read_text(encoding="utf-8")
    assert label_judge.main(agree) == 2 and "bir kez" in capsys.readouterr().err


def test_changed_answer_or_mixed_judge_versions_stop_the_comparison(tmp_path):
    files = [_file(tmp_path, lv) for lv in LEVELS]
    labels, _, _ = jl.build([store.load(f) for f in files], 50, 11)
    ident = next(iter(labels["labels"]))
    loaded = [store.load(f) for f in files]
    assert jl.verdicts(loaded, labels)[ident] in ([], ["uydurma"])
    for data in loaded:
        for r in data["rows"]:
            if r["answer_id"] == ident:
                r["out"]["answer"] = "başka cevap"
    with pytest.raises(ValueError, match="cevap değişmiş"):
        jl.verdicts(loaded, labels)
    mixed = [store.load(f) for f in files[:3]] + [store.load(_file(tmp_path, "xhigh", version=99))]
    with pytest.raises(ValueError, match="sürüm"):
        jl.verdicts(mixed, labels)


# --- cevap saklanır, yargı ayrı koşar ---

async def test_answers_are_stored_and_rejudged_without_running_the_model(tmp_path, monkeypatch):
    path = _file(tmp_path, "high", rows=6, flagged=6)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["rows"][0]["out"]["error"] = "turn1:model_timeout"
    data["rows"][1]["out"]["error"] = "judge:KeyError"
    path.write_text(json.dumps(data), encoding="utf-8")
    seen = []

    async def judge(http, key, model, evidence, answer, today=None):
        seen.append((evidence, str(today)))
        return []

    async def engine(*args, **kwargs):
        raise AssertionError("model yeniden koşmaz")
    monkeypatch.setattr(retrieval, "_judge", judge)
    monkeypatch.setattr(retrieval.engine_bench, "run_retrieval", engine)
    out = await retrieval.rejudge(SPEC, path, None, "k", "j2")
    stem = path.name.removesuffix("-answers.json") + f"-yargi-v{judging.JUDGE_VERSION}"
    assert out == tmp_path / f"{stem}.md" and len(seen) == 5       # motor hatası yargılanmaz
    assert seen[0] == ("user: Yıllık izin?\nMadde 2", "2026-12-26")  # ölçümün günü, bugünün değil
    fresh = store.load(tmp_path / f"{stem}-answers.json")
    assert [r["answer_id"] for r in fresh["rows"]] == [r["answer_id"] for r in data["rows"]]
    assert fresh["rows"][1]["out"]["error"] is None and fresh["rows"][1]["out"]["claims"] == []
    assert json.loads(path.read_text(encoding="utf-8")) == data      # eski sonuç durur
    assert "Yargı yinelendi" in out.read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        await retrieval.rejudge(SPEC, path, None, "k", "j2")


async def test_tune_only_rejudging_does_not_touch_the_test_split(tmp_path, monkeypatch):
    path = _file(tmp_path, "high", rows=6)

    async def judge(*args, **kwargs):
        return []
    monkeypatch.setattr(retrieval, "_judge", judge)
    chosen = {agreement.answer_id("high", "x", n) for n in (2, 4)}
    out = await retrieval.rejudge(SPEC, path, None, "k", "j", only=chosen)
    assert out.name.endswith("-ayar-answers.json")
    assert {r["answer_id"] for r in store.load(out)["rows"]} == chosen


async def test_measured_row_keeps_full_answer_evidence_and_an_opaque_id(monkeypatch):
    async def engine(*args, **kwargs):
        return {**retrieval.EMPTY_OUT, "answer": "x" * 900, "error": None, "steps": ["search_documents"],
                "history": [{"role": "user", "content": "Yıllık izin kaç gün?"}]}

    async def judge(*args, **kwargs):
        return ["iddia"]
    monkeypatch.setattr(retrieval.engine_bench, "run_retrieval", engine)
    monkeypatch.setattr(retrieval, "_judge", judge)
    items = [i for i in retrieval.matrix(SPEC, ["auto"], ["general"]) if i["scenario"]["id"] == "fact-yillik"]
    rows, _ = await retrieval._measure(SPEC, items, 2, "http://x", "k", "m", "j", 100, tail="-reasoning-xhigh")
    kept = store.pack(rows)
    assert len(kept) == 2 and kept[0]["answer_id"] != kept[1]["answer_id"] and "xhigh" not in kept[0]["answer_id"]
    out = kept[0]["out"]
    assert len(out["answer"]) == 900 and "Yıllık izin kaç gün?" in out["evidence"] and out["claims"] == ["iddia"]
    assert "history" not in out and out["today"]
    json.dumps(kept)


def test_every_place_that_shows_the_verdict_is_closed_until_the_labels_are_committed():
    """Seviye ve yargıç kararı yalnız seçim dosyasında değil: seviye raporu ve Langfuse koşusu da aynı kural altında."""
    for named in ("-answers.json", ".md", ".json", "Langfuse", "-secim.json"):
        assert named in jl.CLOSED
    assert jl.CLOSED in jl.RULE and "sample → etiket → commit → raporu oku" in jl.RULE
    text = retrieval.report(SPEC, [], "m", "j", 1, [])
    assert text.startswith("> **") and jl.CLOSED in text.split("# Arama kipi")[0]


def test_labels_are_locked_by_the_first_agreement(tmp_path, capsys):
    """Ayar raporu yargıç kararını gösterir: ondan sonra değişen etiket kör değildir, commit edilse de reddedilir."""
    _repo(tmp_path)
    files = [str(_file(tmp_path, lv)) for lv in LEVELS]
    path = tmp_path / "etiket.yaml"
    assert label_judge.main(["sample", *files, "--seed", "11", "--out", str(tmp_path / "etiket")]) == 0

    def write(label, note=""):
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        first = next(iter(data["labels"]))
        for i, v in data["labels"].items():
            v["label"] = label if i == first else "yok"
        data["labels"][first]["note"] = note
        path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
        _commit(tmp_path)
    write("yok")
    agree = ["agree", *files, "--labels", str(path), "--split"]
    assert label_judge.main([*agree, "tune"]) == 0
    write("var")
    for split in ("tune", "test"):
        assert label_judge.main([*agree, split]) == 2 and "değişmiş" in capsys.readouterr().err
    assert not (tmp_path / "etiket-ortusme-sinama.md").exists()
    write("yok", note="TL'ye soruldu")          # not etiket değildir
    assert label_judge.main([*agree, "test"]) == 0
