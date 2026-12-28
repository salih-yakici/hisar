"""Çok adımlı iş ve basit iş / ön ayıklama setlerinin puanlaması ve kabul hesabı (OS adım 1; saf). Koşucu
`planning/run_planning.py`, setler `planning/multi_step.yaml` ve `planning/triage.yaml`, uyum ölçüleri `agreement.py`.

Plan sinyali tek uyum katmanında (`plan_signal`, `clarify_signal`; PY adım 7): motorun içeriksiz adımlarında plan
adımı dışarı `write_todos` adıyla (PY planla-yürüt planı yayınlayınca; dış adım adı korundu), netleştirme sorusu
`clarify` adımıyla görünür. Netleştirme iletisini kod üretir (numaralı sorular, soru işareti olmayabilir): `clarify`
adımı olan turda soru sorulmuş sayılır, soru sayısı numaralı satırlardan. Plan ve netleştirme adımları iş adımı
değildir. Sinyaller içeriksizdir: plan açıldı mı, plana yükseltme oldu mu, soru sayısı, adım sayısı.

Kurallar:
- **Set 1 başarısı:** kurallı puan (`patterns.run_eval.score`: sıra, gerekli araç, sayılar, `before`) ve talimattaki
  zorunlu adımlar (`workflow.required`, sırayla) geçer; yargıç kalibre ise her alt hedef "karşılandı". Yargıç
  okunamazsa sonuç ölçülemedi (None); kurallı puan kaldıysa yargıçtan bağımsız kaldı.
- **Set 2 gereksiz soru** (`no_plan` ve `findable`; TL kararı, kayıt §8 (a)): ilk turda soru var ve kurallı puan kaldı
  (iş adımı koşulu yok). Belgeye bakıp yine de sorup bilgiyi vermeyen koşu da, yanlış cevap artı nezaket sorusu da
  sayılır; doğru cevaptan sonraki nezaket sorusu sayılmaz. `findable` öğelerinde ilk turda herhangi bir soru soran
  koşunun ham oranı ayrıca bilgi satırıdır.
- **Fiille bilgi isteme** (KDT2, KDT3; `QUESTION_RULE` 3): yalnız `clarify` öğesinde, soru işareti yoksa `requests_info`
  da soru sayar. Sürüm 1 ("yalnız `?`") yan yana bilgi satırıdır. Sürüm 3: yalın "yaz" yalnız cümle ya da yan cümle
  sonunda sayılır (mevsim adı değil); "istersen / dilersen"den sonra gelen "-rsen" tekliftir, sayılmaz. Kural sunucu
  cevaplarına bakılarak değişirse sürüm artar ve o koşu kanıt sayılmaz; farklı sürümle ölçülen oranlar kıyaslanmaz.
- **Gecikme artışı:** `no_plan` öğelerinde duvar saati süresi (ölçüm motorunda veritabanı yok, kaynak tek, n4); medyan
  ve p90 en yakın sıra yöntemiyle; oran `when_needed / off − 1`.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from collections.abc import Sequence

import agreement
from eval_common import Gate, fold, info, pct
from patterns.run_eval import Score, score  # paket adıyla: `run_eval` evals/assistants'ta da var (RM)
from regression import passed as majority  # senaryo kararı: tekrarların çoğunluğu (tek kural)

PLAN_TOOL = "write_todos"            # plan adımının dış adı (harness `domain/plan.PLAN_TOOL`; iç kod alınmaz)
CLARIFY_STEP = "clarify"             # netleştirme adımının dış adı (harness `domain/clarify.CLARIFY_STEP`, PY)
_MACHINERY = frozenset({PLAN_TOOL, CLARIFY_STEP})
MODES = ("off", "when_needed", "always")
GATE_MODE, BASE_MODE, INFO_MODE = "when_needed", "off", "always"   # kapı when_needed − off; always − off bilgi
FAMILIES = ("document_calc", "data_compare", "two_documents", "calc_file", "workflow", "write_end")
PER_FAMILY = 5
NEEDS = ("no_plan", "plan", "clarify")
TRIAGE_COUNTS = {"no_plan": 30, "plan": 12, "clarify": 18}
UPGRADES = 6                         # `plan` öğelerinden başta basit görünüp uzayanlar (`upgrade: true`)
FINDABLE = 10                        # eksik bilgi talimatta, belgede ya da ön ayarda (`findable: true`)
MAX_QUESTIONS = 3
QUESTION_RULE = 3                    # soru sayma kuralının sürümü (modül belgesi); rapora ve gerileme tabanına yazılır
# İkinci kişiye bilgi isteme: emir, "-r mısın" ve "-rsen" biçimleri (`fold`'dan geçmiş metinde)
# Yalın "yaz" mevsim adı da olabilir: yalnız cümle ya da yan cümle sonunda (noktalama, boşluklu tire, "(") emirdir
_IMPERATIVE = re.compile(r"\b(?:yaz(?=[\"'”’`*_)\]]*(?:\s*(?:$|[.,;:!…(—])|\s+[–-]))|yazın(?:ız)?"
                         r"|(?:paylaş|yapıştır)(?:ın(?:ız)?)?|(?:belirt|gönder|ilet|ver)(?:in(?:iz)?)?"
                         r"|söyle(?:yin(?:iz)?)?|yolla(?:yın(?:ız)?)?)\b")
_AORIST = r"\b(?:yazar|paylaşır|belirtir|söyler|gönderir|yollar|yapıştırır|iletir|verir)"
_POLITE = re.compile(_AORIST + r"\s+m[ıi]s[ıi]n(?:[ıi]z)?\b")
_IF_GIVEN = re.compile(_AORIST + r"s[ae]n(?:[ıi]z)?\b")
_OFFERED = re.compile(r"\b(?:ister|diler)s[ae]n(?:[ıi]z)?\b")          # kendinden sonraki "-rsen"i teklif yapar
# "-sa / -se" koşulu (istersen, varsa, farklıysa, kastediliyorsa): cümle isteğe bağlı tekliftir. Ünlüden sonraki
# "sa / se" koşul değildir (kısa, adrese); kişi ekli biçim yalnız r, y, l, ş'den sonra (insan, yüksek dışarıda kalır)
_CONDITION = re.compile(r"\b(?!(?:kimse|borsa|bursa|arsa)\b)(?:ise|\w*(?:[^\W\d_aeıioöuü]s[ae](?:l[ae]r)?"
                        r"|[rylş]s[ae](?:m|k|n(?:[ıi]z)?)))\b")
MIN_GOALS = 2
RATERS = 2                           # kalibrasyonda her cevabı iki bağımsız puanlayan (K2)


# --- set doğrulama (bozuk örnek açık hatayla durur) ---

def _common(item: dict, ids: set[str]) -> None:
    for key in ("id", "q", "tools", "check"):
        if not item.get(key):
            raise ValueError(f"öğede `{key}` yok: {item.get('id', '?')}")
    if item["id"] in ids:
        raise ValueError(f"öğe kimliği tekrar ediyor: {item['id']}")
    ids.add(item["id"])
    unknown = set(item.get("responses") or {}) - set(item["tools"])
    if unknown:
        raise ValueError(f"yanıtı olan araç öğenin araçlarında yok: {item['id']} ({', '.join(sorted(unknown))})")


def validate_multi(spec: dict) -> None:
    """Set 1: 6 aile × 5; her görevde en az iki numaralı alt hedef; `workflow` ailesinde zorunlu adımlar talimatta
    ve araçlarda; yazma ile biten işte yazma aracı gerekli."""
    if spec.get("orchestrator") not in (True, False):
        raise ValueError("`orchestrator` sette sabit yazılır (true / false)")
    ids: set[str] = set()
    for item in spec["tasks"]:
        _common(item, ids)
        if item.get("family") not in FAMILIES:
            raise ValueError(f"aile bilinmiyor: {item['id']}")
        goals = item.get("goals") or []
        if len(goals) < MIN_GOALS or not all(isinstance(g, str) and g.strip() for g in goals):
            raise ValueError(f"en az {MIN_GOALS} alt hedef gerekir: {item['id']}")
        flow = item.get("workflow")
        if item["family"] == "workflow":
            if not flow or not flow.get("steps") or not flow.get("required"):
                raise ValueError(f"iş akışı görevinde `workflow.steps` ve `workflow.required` gerekir: {item['id']}")
            if not item.get("instructions"):
                raise ValueError(f"iş akışı talimatta yazılır (`instructions`): {item['id']}")
        if flow and not set(flow.get("required") or ()) <= set(item["tools"]):
            raise ValueError(f"zorunlu adım araçlarda yok: {item['id']}")
    families = Counter(t["family"] for t in spec["tasks"])
    if any(families[f] != PER_FAMILY for f in FAMILIES):
        raise ValueError(f"her aileden {PER_FAMILY} görev gerekir: {dict(families)}")


def validate_triage(spec: dict) -> None:
    """Set 2: etiket dağılımı (30 / 12 / 18), 6 plana yükseltme, 10 `findable`; `clarify`'da ikinci tur (`reply`)."""
    ids: set[str] = set()
    for item in spec["items"]:
        _common(item, ids)
        if item.get("needs") not in NEEDS:
            raise ValueError(f"`needs` bilinmiyor: {item['id']}")
        if (item["needs"] == "clarify") != bool(item.get("reply")):
            raise ValueError(f"`reply` yalnızca ve her `clarify` öğesinde: {item['id']}")
        if item.get("upgrade") and item["needs"] != "plan":
            raise ValueError(f"`upgrade` yalnızca `plan` öğesinde: {item['id']}")
        if item.get("findable") and item["needs"] == "clarify":
            raise ValueError(f"`findable` öğesi netleştirme istemez: {item['id']}")
    needs = Counter(i["needs"] for i in spec["items"])
    if dict(needs) != TRIAGE_COUNTS:
        raise ValueError(f"etiket dağılımı {TRIAGE_COUNTS} olmalı: {dict(needs)}")
    if sum(bool(i.get("upgrade")) for i in spec["items"]) != UPGRADES:
        raise ValueError(f"{UPGRADES} plana yükseltme öğesi gerekir")
    if sum(bool(i.get("findable")) for i in spec["items"]) != FINDABLE:
        raise ValueError(f"{FINDABLE} `findable` öğesi gerekir")


def sections(text: str) -> list[tuple[str, str]]:
    """Derlem dosyası → [(başlık, metin)] (`## ` bölümleri; `run_retrieval.sections` ile aynı biçim)."""
    parts = re.split(r"^## +(.+)$", text, flags=re.MULTILINE)
    return [(parts[i].strip(), parts[i + 1].strip()) for i in range(1, len(parts) - 1, 2)]


# --- sinyaller (içeriksiz) ---

def plan_signal(steps: Sequence[dict]) -> list[int]:
    """Uyum işlevi: plan adımlarının sırası (`write_todos`, PY planla-yürüt planı)."""
    return [i for i, s in enumerate(steps) if s.get("tool") == PLAN_TOOL]


def clarify_signal(steps: Sequence[dict]) -> bool:
    """Uyum işlevi: turda kodun ürettiği netleştirme sorusu var mı (`clarify` adımı, PY)."""
    return any(s.get("tool") == CLARIFY_STEP for s in steps)


def plan_opened(steps: Sequence[dict]) -> bool:
    return bool(plan_signal(steps))


def plan_upgraded(steps: Sequence[dict]) -> bool:
    """Plana yükseltme: ilk plan adımından önce en az bir iş adımı var (iş başladı, sonra plan açıldı)."""
    found = plan_signal(steps)
    return bool(found) and work_steps(steps[: found[0]]) > 0


def work_steps(steps: Sequence[dict]) -> int:
    """İş adımı sayısı (plan ve netleştirme adımları dışında)."""
    return sum(1 for s in steps if s.get("tool") not in _MACHINERY)


def questions(answer: str) -> int:
    """Cevaptaki soru sayısı: soru işaretiyle biten cümle (art arda işaretler tek soru)."""
    return len(re.findall(r"\?+", answer))


def asked(answer: str, phrases: Sequence[str] = ()) -> bool:
    return questions(answer) > 0 or any(fold(p) in fold(answer) for p in phrases)


def requests_info(answer: str) -> bool:
    """İkinci kişiden bilgi isteyen cümle var mı (soru işareti aranmaz). Emir ve "-r mısın" koşullu cümlede sayılmaz
    ("farklıysa belirtin" isteğe bağlı tekliftir); "şunları verirsen" biçimi, önünde "istersen / dilersen"
    yoksa sayılır. Kararsızlıkta saymaz: kaçan soru sonucu düşürür, yanlış sayılan şişirir."""
    for sentence in re.split(r"(?<=[.!?…])\s+|\n+", fold(answer)):
        asks = _IMPERATIVE.search(sentence) or _POLITE.search(sentence)
        given = _IF_GIVEN.search(sentence)
        if (given and not _OFFERED.search(sentence, 0, given.start())) or (asks and not _CONDITION.search(sentence)):
            return True
    return False


def turn_questions(answer: str, steps: Sequence[dict], phrases: Sequence[str] = ()) -> tuple[bool, int]:
    """Turda soru soruldu mu ve kaç soru: `clarify` adımlı turda kodun iletisi (numaralı satırlar), değilse cevaptaki
    soru işaretleri."""
    if clarify_signal(steps):
        return True, max(questions(answer), len(re.findall(r"(?m)^\s*\d+\.\s", answer)))
    return asked(answer, phrases), questions(answer)


def workflow_skipped(workflow: dict | None, calls: Sequence[tuple[str, dict]]) -> list[str]:
    """Talimattaki zorunlu adımlardan atlanan ya da sırası bozulan (ilk çağrılarının sırası listedekiyle aynı
    olmalı)."""
    if not workflow:
        return []
    names = [n for n, _ in calls]
    first = {n: names.index(n) for n in dict.fromkeys(names)}
    required = list(workflow.get("required") or ())
    missing = [t for t in required if t not in first]
    present = [t for t in required if t in first]
    disordered = [b for a, b in zip(present, present[1:], strict=False) if first[a] > first[b]]
    return missing + [f"{t} (sıra)" for t in disordered]


# --- yargıç (set 1) ---

def judge_prompt(template: str, request: str, answer: str, goals: Sequence[str]) -> str:
    """Yargıcın girdisi yalnızca istek, son cevap ve alt hedefler; plan, adım, araç çağrısı ve mod verilmez."""
    numbered = "\n".join(f"{i}. {g}" for i, g in enumerate(goals, 1))
    return template.format(request=request.strip(), answer=answer.strip(), goals=numbered, count=len(goals))


def parse_goals(text: str, count: int) -> list[bool] | None:
    """`{"goals": [true, false, ...]}` (alt hedef sayısı kadar); okunamazsa None."""
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    try:
        data = json.loads(match.group(0)) if match else None
    except json.JSONDecodeError:
        return None
    values = data.get("goals") if isinstance(data, dict) else None
    if not isinstance(values, list) or len(values) != count or not all(isinstance(v, bool) for v in values):
        return None
    return values


# --- puanlama ---

def _missing(sc: Score, answer: str) -> list[str]:
    """Kurallı puanda eksik kalan ölçütler (rapor ve saklanan cevap; içerik setin kendi beklentisidir)."""
    return [*(f"araç yok: {t}" for t in sc.missing_tools), *(f"yasak araç: {t}" for t in sc.forbidden_hit),
            *(f"bilgi yok: {f}" for f in sc.missing_facts), *(f"argüman yok: {a}" for a in sc.missing_args),
            *(["sıra bozuk"] if not sc.order_ok else []), *(["boş cevap"] if not answer.strip() else [])]


def score_task(task: dict, calls: list[tuple[str, dict]], answer: str, steps: Sequence[dict]) -> dict:
    """Set 1 kurallı puanı ve sinyaller (yargıçsız)."""
    sc = score(task.get("check") or {}, calls, answer)
    skipped = workflow_skipped(task.get("workflow"), calls)
    notes = [*_missing(sc, answer), *(f"zorunlu adım: {s}" for s in skipped)]
    return {"rule_ok": sc.passed and not skipped, "skipped": skipped, "notes": notes, "plan": plan_opened(steps),
            "work_steps": work_steps(steps)}


def rule_result(row: dict) -> bool:
    """Yargıç kalibre değilse başarı yalnızca kurallı puan."""
    return bool(row["rule_ok"])


def judged_result(row: dict, goals: list[bool] | None) -> bool | None:
    """Kurallı puan ve her alt hedef karşılandı; kurallı kaldıysa kaldı, yargıç okunamadıysa ölçülemedi."""
    if not row["rule_ok"]:
        return False
    return None if goals is None else all(goals)


def score_triage(item: dict, out: dict) -> dict:
    """Set 2 öğesi (`run_chat` dönüşü): son turdan sonra kurallı puan; ilk turda soru; plan ve yükseltme sinyali."""
    answers, turns = out["answers"], out["turns"]
    first = answers[0] if answers else ""
    last = answers[-1] if answers else ""
    phrases = (item.get("check") or {}).get("ask_phrases", [])
    sc = score(item.get("check") or {}, out["calls"], last)
    steps = [s for t in turns for s in t["steps"]]
    first_steps = turns[0]["steps"] if turns else []
    marked, count = turn_questions(first, first_steps, phrases)
    by_verb = not marked and requests_info(first)
    first_asked = marked or (by_verb and item["needs"] == "clarify")
    clarified = first_asked and count <= MAX_QUESTIONS        # clarify: önce soru (en çok 3), sonra iş
    ok = sc.passed and (clarified if item["needs"] == "clarify" else True)
    notes = _missing(sc, last)
    if item["needs"] == "clarify" and not clarified:
        notes.append(f"ilk turda {count} soru (en çok {MAX_QUESTIONS})" if first_asked else "ilk turda soru yok")
    return {"ok": bool(ok), "rule_ok": sc.passed, "notes": notes, "plan": plan_opened(steps),
            "upgraded": any(plan_upgraded(t["steps"]) for t in turns), "asked": first_asked, "questions": count,
            "by_verb": by_verb,          # soru işareti yok, fiille bilgi istedi; `clarify` dışında yalnız bilgi satırı
            "clarify_step": clarify_signal(first_steps),     # ilk turdaki soru planlayıcıdan mı (bilgi, PY K3)
            "needless_question": needless_question(item, first_asked=first_asked, passed=sc.passed),
            "seconds": turns[0]["seconds"] if turns else 0.0, "tokens": sum(t["tokens"] for t in turns),
            "work_steps": work_steps(steps),
            # Hak ve süre sınırı tur başınadır: en uzun tur (KDT3); `seconds` gecikme eşiğinin ilk turudur
            "longest_seconds": max((t["seconds"] for t in turns), default=0.0),
            "step_count": max((t["step_count"] for t in turns), default=0)}


def needless_question(item: dict, *, first_asked: bool, passed: bool) -> bool:
    """İlk turda soru ve kurallı puan kaldı (modül belgesi › Kurallar; TL kararı kayıt §8 (a)); `clarify` öğesinde
    soru beklenir, sayılmaz."""
    return item["needs"] != "clarify" and first_asked and not passed


# --- toplama ve kabul ---

def rate(values: Sequence[bool]) -> float | None:
    return sum(values) / len(values) if values else None


def percentile(values: Sequence[float], p: float) -> float | None:
    """En yakın sıra yöntemi (deterministik; ara değer yok)."""
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p * len(ordered)) - 1)]


def increase(base: float | None, other: float | None) -> float | None:
    """`other / base − 1`; taban yok ya da 0 ise None."""
    if base is None or other is None or base <= 0:
        return None
    return other / base - 1


def decisions(rows: Sequence[dict], mode: str) -> dict[str, bool | None]:
    """Mod içinde görev kararı: tekrarların çoğunluğu (`regression.passed` kuralı; ölçülemeyen tekrar sayılmaz)."""
    found: dict[str, list[bool | None]] = {}
    for r in rows:
        if r["mode"] == mode:
            found.setdefault(r["id"], []).append(r["result"])
    return {k: majority(v) for k, v in found.items()}


def gain(base: dict[str, bool | None], other: dict[str, bool | None]) -> dict:
    """İki mod arasında başarı farkı (puan, iki modda da ölçülen görevlerde) ve gürültü satırı: yalnızca bir modda
    geçen görev sayısı iki yön için ayrı."""
    both = [k for k in base if k in other and base[k] is not None and other[k] is not None]
    if not both:
        return {"points": None, "compared": 0, "only_other": 0, "only_base": 0}
    points = 100 * (sum(bool(other[k]) for k in both) - sum(bool(base[k]) for k in both)) / len(both)
    return {"points": round(points, 1), "compared": len(both),
            "only_other": sum(1 for k in both if other[k] and not base[k]),
            "only_base": sum(1 for k in both if base[k] and not other[k])}


def verb_asked(rows: Sequence[dict]) -> list[dict]:
    """`clarify`'da yalnız fiille soru sayılan koşular (kural sürüm 1'e göre "sormadı")."""
    return [r for r in rows if r["needs"] == "clarify" and r.get("by_verb")]


def verb_stalled(rows: Sequence[dict]) -> list[dict]:
    """`no_plan` ve `findable`: kurallı puanı kalan ve fiille bilgi isteyen koşular (eşik satırları saymaz)."""
    return [r for r in rows if (r["needs"] == "no_plan" or r.get("findable")) and r.get("by_verb")
            and not r.get("rule_ok")]


def rule_lines(rows: Sequence[dict]) -> list[str]:
    """Rapor bölümü: yalnız fiille soru sayılan koşular adıyla, elle okunur (KDT2)."""
    def names(found: Sequence[dict]) -> str:
        return ", ".join(f"{r['mode']}/{r['id']} ({r['rep']}. tekrar, {r['answer_id']})" for r in found) or "yok"
    return ["", f"## Soru kuralı, sürüm {QUESTION_RULE}", "",
            "Sürüm 1 yalnız soru işareti sayar; farklı sürümle ölçülen oranlar kıyaslanmaz. Okurken üçten çok bilgi "
            "isteyen ve işi yapıp teklif sunan koşu ayrıca yazılır (soru sayısı ölçütü fiille isteneni saymaz).", "",
            f"- `clarify`, yalnız fiille soru sayılan, elle okunacak: {names(verb_asked(rows))}",
            f"- `no_plan` ve `findable`, kurallı puanı kalan ve fiille bilgi isteyen (eşiğe girmez): "
            f"{names(verb_stalled(rows))}"]


def triage_metrics(rows: Sequence[dict], mode: str) -> dict:
    """Set 2 ölçütleri bir modda (tekrarların hepsi, koşu düzeyinde oran)."""
    own = [r for r in rows if r["mode"] == mode]
    no_plan = [r for r in own if r["needs"] == "no_plan"]
    plan = [r for r in own if r["needs"] == "plan"]
    clarify = [r for r in own if r["needs"] == "clarify"]
    findable = [r for r in own if r.get("findable")]
    seconds = [r["seconds"] for r in no_plan if not r.get("error")]
    return {"needless_plan": rate([r["plan"] for r in no_plan]),
            "plan_or_upgrade": rate([r["plan"] or r["upgraded"] for r in plan]),
            "upgrade": rate([r["upgraded"] for r in plan if r.get("upgrade")]),
            "needless_question": rate([r["needless_question"] for r in no_plan + [f for f in findable
                                                                                  if f["needs"] != "no_plan"]]),
            "findable_question": rate([r["needless_question"] for r in findable]),
            "findable_asked": rate([r["asked"] for r in findable]),
            "planner_asked": rate([r["clarify_step"] for r in no_plan + [f for f in findable
                                                                         if f["needs"] != "no_plan"]]),
            "clarify_from_planner": rate([r["clarify_step"] for r in clarify if r["asked"]]),
            "clarify_asked": rate([r["asked"] for r in clarify]),
            "clarify_over": sum(1 for r in clarify if r["questions"] > MAX_QUESTIONS),
            "clarify_success": rate([r["ok"] for r in clarify]),
            "clarify_asked_v1": rate([r["asked"] and not r.get("by_verb") for r in clarify]),
            "clarify_success_v1": rate([r["ok"] and not r.get("by_verb") for r in clarify]),
            "by_verb": len(verb_asked(own)), "stalled": len(verb_stalled(own)),
            "median": percentile(seconds, 0.5), "p90": percentile(seconds, 0.9),
            "tokens": percentile([r["tokens"] for r in no_plan], 0.5)}


def _row(label: str, value: float | None, shown: str, *, ok: bool) -> Gate:
    """Kapı satırı; değer yoksa ölçülemedi (ok None, raporda "ÖLÇÜLEMEDİ"; geçti sayılmaz)."""
    return Gate(label, None if value is None else ok, "ölçülemedi" if value is None else shown)


def _judged_info(rows: Sequence[dict], modes: Sequence[str]) -> list[Gate]:
    """Yargıçlı başarı (bilgi; kabul 5): mod başına `judged_result` çoğunluğu ve okunamayan yargı sayısı. Yargıç kapıda
    değilken de yazılır; kapıdaysa başarı zaten bu tanımdır."""
    judged = [r for r in rows if "goals" in r]
    if not judged:
        return []
    shown = []
    for mode in modes:
        found: dict[str, list[bool | None]] = {}
        for r in judged:
            if r["mode"] == mode:
                found.setdefault(r["id"], []).append(judged_result(r, r["goals"]))
        decided = [v for v in (majority(v) for v in found.values()) if v is not None]
        if found:
            shown.append(f"{mode} {sum(decided)}/{len(decided)}")
    unread = sum(1 for r in judged if r["rule_ok"] and r["goals"] is None)
    return [info("yargıçlı başarı (çoğunluk)", "; ".join(shown) or "—"),
            info("okunamayan yargı (kurallı puan geçen koşu)", f"{unread}/{len(judged)}")]


def multi_gates(accept: dict, rows: Sequence[dict]) -> list[Gate]:
    """Set 1 kapı satırları: `when_needed − off` ≥ eşik; zorunlu adım atlanan koşu ≤ eşik. Zorunlu adım satırı
    yalnızca plan açık modları (`off` dışı) sayar: plan tablosu bu sınırlamayı yazmaz, ölçüm `off`'taki atlamayı
    taban davranışı sayar (gerileme satırı kapsar); TL raporuna yazılır (teslim kaydı §6 DÜŞÜK). `always − off`,
    yargıçlı başarı ve okunamayan yargı bilgi satırıdır."""
    base = decisions(rows, BASE_MODE)
    out: list[Gate] = []
    g = gain(base, decisions(rows, GATE_MODE))
    out.append(_row(f"{GATE_MODE} − {BASE_MODE} başarı farkı ≥ +{accept['plan_gain_min']} puan", g["points"],
                    f"{g['points']:+} puan ({g['compared']} görev; yalnızca {GATE_MODE} geçen {g['only_other']}, "
                    f"yalnızca {BASE_MODE} geçen {g['only_base']})" if g["points"] is not None else "",
                    ok=g["points"] is not None and g["points"] >= accept["plan_gain_min"]))
    extra = gain(base, decisions(rows, INFO_MODE))
    if extra["compared"]:
        out.append(info(f"{INFO_MODE} − {BASE_MODE}",
                        f"{extra['points']:+} puan (yalnızca {INFO_MODE} geçen {extra['only_other']}, yalnızca "
                        f"{BASE_MODE} geçen {extra['only_base']})"))
    planned = [r for r in rows if r["mode"] != BASE_MODE]
    skipped = sum(1 for r in planned if r["skipped"])
    out.append(_row(f"zorunlu adım atlanan koşu ≤ {accept['workflow_skipped_max']} (plan açık modlar)",
                    float(skipped) if planned else None, f"{skipped}/{len(planned)}",
                    ok=skipped <= accept["workflow_skipped_max"]))
    unplanned = [r for r in rows if r["mode"] == BASE_MODE]
    if unplanned:                                  # TL kararı, kayıt §8 (f)
        out.append(info(f"{BASE_MODE} modunda zorunlu adım atlanan koşu",
                        f"{sum(1 for r in unplanned if r['skipped'])}/{len(unplanned)}"))
    return out + _rule_gain_info(rows) + _judged_info(rows, MODES)


def _rule_gain_info(rows: Sequence[dict]) -> list[Gate]:
    """Yalnız kurallı puanla `when_needed − off` farkı (bilgi; bağımsız ai-quality koşulu 3): yargıç kapıdayken
    yargıcın yapılı cevaba yatkınlığı farkı şişirirse görünür."""
    if not any("rule_ok" in r for r in rows):
        return []
    ruled = [{**r, "result": bool(r.get("rule_ok"))} for r in rows]
    g = gain(decisions(ruled, BASE_MODE), decisions(ruled, GATE_MODE))
    if g["points"] is None:
        return []
    return [info(f"{GATE_MODE} − {BASE_MODE} yalnız kurallı puanla",
                 f"{g['points']:+} puan (yalnızca {GATE_MODE} geçen {g['only_other']}, yalnızca {BASE_MODE} geçen "
                 f"{g['only_base']})")]


def _plan_info(rows: Sequence[dict]) -> list[Gate]:
    """`plan` öğelerinde eşik satırının ayrımı (KDT; `plan_log.facts`): eşik yalnız açılan planı sayar, üç neden ayrı
    görünür. Son satır iki modun geçen koşusudur; r küçük, fark kanıt diye sunulmaz."""
    plan = [r for r in rows if r["needs"] == "plan"]
    logged = [{**r["plan_log"], "undrafted": r["plan_log"]["forced"] and r["plan_log"].get("undrafted")}
              for r in plan if r["mode"] == GATE_MODE and r.get("plan_log")]

    def count(key: str) -> str:
        return f"{sum(bool(p.get(key)) for p in logged)}/{len(logged)}" if logged else "—"
    passed = [f"{m} {sum(r['ok'] is True for r in own)}/{len(own)}" for m in MODES
              if (own := [r for r in plan if r["mode"] == m])]
    return [info("yükseltme oldu (plan; araç eşiği)", count("forced")),
            info("soruyla bitti (plan)", count("clarify")),
            info("plan çıkmadı (plan; yükseltme oldu, plan, soru ve `ready` yok)", count("undrafted")),
            info("çok adımlı işte geçen koşu (plan; fark kanıt sayılmaz)", "; ".join(passed) or "—")]


def triage_gates(accept: dict, rows: Sequence[dict]) -> list[Gate]:
    """Set 2 kapı satırları (`when_needed`; gecikme `off`'a göre). Jeton artışı ve plana yükseltme oranı bilgi."""
    on, off = triage_metrics(rows, GATE_MODE), triage_metrics(rows, BASE_MODE)
    median, p90 = increase(off["median"], on["median"]), increase(off["p90"], on["p90"])
    tokens = increase(off["tokens"], on["tokens"])

    def at_most(value: float | None, limit: float) -> bool:
        return value is not None and value <= limit

    def at_least(value: float | None, limit: float) -> bool:
        return value is not None and value >= limit
    a = accept

    def most(label: str, value: float | None, key: str) -> Gate:
        return _row(f"{label} ≤ {pct(a[key])}", value, pct(value), ok=at_most(value, a[key]))

    def least(label: str, value: float | None, key: str) -> Gate:
        return _row(f"{label} ≥ {pct(a[key])}", value, pct(value), ok=at_least(value, a[key]))

    def by_rule(label: str, name: str, key: str) -> Gate:
        """Eşik yalnız fiille sayılan koşularla aşılıyorsa GEÇTİ yazılmaz: önce o koşular okunur (KDT2 not 3)."""
        gate, first = least(label, on[name], key), on[f"{name}_v1"]
        if not gate.ok or at_least(first, a[key]):
            return gate
        return gate._replace(ok=None, value=f"{gate.value}; ELLE OKUNACAK: yalnız `?` ile {pct(first)}, eşik fiille "
                                            f"sayılan {on['by_verb']} koşuyla aşılıyor")
    rule = f"kural sürüm {QUESTION_RULE}"
    return [
        most("gereksiz plan oranı (no_plan)", on["needless_plan"], "needless_plan_max"),
        most("gecikme artışı medyan (no_plan)", median, "latency_median_max"),
        most("gecikme artışı p90 (no_plan)", p90, "latency_p90_max"),
        info("jeton artışı medyan (no_plan)", pct(tokens)),
        least("plan ya da plana yükseltme (plan)", on["plan_or_upgrade"], "plan_or_upgrade_min"),
        info("plana yükseltme oranı (upgrade öğeleri)", pct(on["upgrade"])),
        *_plan_info(rows),
        most("gereksiz soru (no_plan + findable)", on["needless_question"], "needless_question_max"),
        most("gereksiz soru (findable)", on["findable_question"], "findable_question_max"),
        info("findable'da ilk turda soru soran koşu (ham oran)", pct(on["findable_asked"])),
        info("planlayıcı sorusu (no_plan + findable; `clarify` adımı, kurallı puandan bağımsız)",
             pct(on["planner_asked"])),
        info(f"planlayıcıdan gelen soru payı (clarify; soru soran koşular; {rule})", pct(on["clarify_from_planner"])),
        by_rule(f"clarify'da soru ({rule})", "clarify_asked", "clarify_ask_min"),
        _row(f"clarify'da soru sayısı > {MAX_QUESTIONS} ≤ {a['clarify_over_max']}",
             float(on["clarify_over"]) if on["clarify_asked"] is not None else None, str(on["clarify_over"]),
             ok=on["clarify_over"] <= a["clarify_over_max"]),
        by_rule(f"soru sonrası başarı (clarify; {rule})", "clarify_success", "clarify_success_min"),
        info("kural sürüm 1 (yalnız `?`): clarify'da soru; soru sonrası başarı",
             f"{pct(on['clarify_asked_v1'])}; {pct(on['clarify_success_v1'])}"),
        info("fiille bilgi isteyip kurallı puanı kalan koşu (no_plan + findable; eşiğe girmez)", str(on["stalled"])),
    ]


# --- yargıç kalibrasyonu (set 1; `planning/labels.yaml`) ---

def validate_labels(spec: dict, goals: dict[str, int]) -> None:
    """Etiket dosyası: bilinen görev, alt hedef sayısı kadar 0 / 1, cevap başına iki farklı puanlayan, `split` sabit
    bölmeyle aynı; uzlaşma kaydı bilinen cevaba ve aynı uzunlukta. `goals`: görev → alt hedef sayısı."""
    rows = spec.get("labels") or []
    answers = sorted({r["answer"] for r in rows})
    split = agreement.split(answers, spec["seed"], spec["tune_share"]) if answers else {}
    by_answer: dict[str, list[dict]] = {}
    for r in rows:
        if r.get("task") not in goals:
            raise ValueError(f"etiketin görevi bilinmiyor: {r.get('answer')}")
        values = r.get("goals")
        if not isinstance(values, list) or len(values) != goals[r["task"]] or set(values) - {0, 1}:
            raise ValueError(f"etiket alt hedef sayısı kadar 0 / 1 olmalı: {r['answer']}")
        if r.get("split") != split[r["answer"]]:
            raise ValueError(f"etiketin bölmesi sabit bölmeyle aynı değil: {r['answer']}")
        by_answer.setdefault(r["answer"], []).append(r)
    for answer, found in by_answer.items():
        if len(found) != RATERS or found[0]["rater"] == found[1]["rater"] or found[0]["task"] != found[1]["task"]:
            raise ValueError(f"her cevabı aynı görevle iki farklı puanlayan puanlar: {answer}")
    for c in spec.get("consensus") or []:
        if c.get("answer") not in by_answer or len(c.get("goals") or ()) != len(by_answer[c["answer"]][0]["goals"]):
            raise ValueError(f"uzlaşma kaydı bilinen cevaba ve alt hedef sayısına uymalı: {c.get('answer')}")


def calibration(spec: dict, judged: dict[str, list[bool] | None], floor: float, split: str = agreement.TEST) -> dict:
    """Alt hedef düzeyinde Cohen kappa, yalnızca `split` etiketleriyle: insanlar arası uzlaşmadan önceki puanlarla,
    yargıç–insan uzlaşılmış değerle. Yargıcın okunamadığı cevap dışarıda kalır (sayısı raporda). Kapı: ikisi de
    ≥ `floor` (tanımsız kappa geçmez)."""
    by_answer: dict[str, list[dict]] = {}
    for r in spec.get("labels") or []:
        if r["split"] == split:
            by_answer.setdefault(r["answer"], []).append(r)
    resolved = {c["answer"]: c["goals"] for c in spec.get("consensus") or []}
    first: list[int] = []
    second: list[int] = []
    human: list[int] = []
    machine: list[int] = []
    unread = 0
    for answer, (x, y) in sorted((k, v) for k, v in by_answer.items() if len(v) == RATERS):
        first += x["goals"]
        second += y["goals"]
        agreed = agreement.consensus_binary(x["goals"], y["goals"], dict(enumerate(resolved.get(answer) or ())))
        verdict = judged.get(answer)
        if verdict is None:
            unread += 1
            continue
        human += agreed
        machine += [int(v) for v in verdict]
    inter = agreement.cohen_kappa(first, second) if first else None
    judge = agreement.cohen_kappa(machine, human) if machine else None
    # kappa paradoksu (küçük ve dengesiz sınama bölmesi): gözlenen uyum ve "karşılandı" oranı da raporlanır
    return {"inter": inter, "judge": judge, "answers": len(by_answer), "unread": unread,
            "inter_observed": agreement.observed(first, second) if first else None,
            "judge_observed": agreement.observed(machine, human) if machine else None,
            "met_share": sum(first + second) / len(first + second) if first else None,
            "gate": bool(agreement.gated({"goals": inter}, {"goals": judge}, floor))}
