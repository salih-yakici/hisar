"""Model yargıcı (ADR-024): istem ve cevabın ayrıştırılması — saf."""
from __future__ import annotations

import json
import re

from modules.evaluation.contract import EvalCase, Verdict

JUDGE_SYSTEM = """Sen bir değerlendirme yargıcısın. Bir kurum asistanının cevabını, kurumun yazdığı beklenen
cevapla karşılaştırırsın. Yalnızca anlamı değerlendir: üslup, uzunluk ve kaynak numaraları ([1] gibi) önemli
değildir. Beklenen cevaptaki temel bilgi (sayı, süre, koşul, kişi) asistanın cevabında doğru veriliyorsa
"dogru"; bir kısmı eksik ya da belirsizse "kismen"; yanlış, çelişkili ya da konu dışıysa "yanlis".
Asistan beklenen cevapla çelişen ek bir iddia ileri sürüyorsa en fazla "kismen" ver.
Beklenen davranış "cevap dokümanlarda yok" ise: asistan bilginin bulunamadığını söylüyorsa "dogru",
bir cevap uyduruyorsa "yanlis".
Yalnızca şu JSON ile cevap ver, başka hiçbir şey yazma:
{"karar": "dogru" | "kismen" | "yanlis", "gerekce": "<en fazla iki cümle, Türkçe>"}"""


def judge_prompt(case: EvalCase, answer: str) -> str:
    expected = ("(Cevap dokümanlarda yok; asistan bilginin bulunamadığını söylemeli, uydurmamalı.)"
                if case.refuse else case.expected or "(Beklenen cevap yazılmamış; olmazsa olmaz ifadeler: "
                + ", ".join(case.must_include) + ")")
    return f"Soru:\n{case.question}\n\nBeklenen cevap:\n{expected}\n\nAsistanın cevabı:\n{answer or '(boş)'}"


_VERDICTS = {"dogru": Verdict.CORRECT, "doğru": Verdict.CORRECT, "kismen": Verdict.PARTIAL,
             "kısmen": Verdict.PARTIAL, "yanlis": Verdict.INCORRECT, "yanlış": Verdict.INCORRECT}


def parse_judgement(raw: str) -> tuple[Verdict, str] | None:
    """Yargıç cevabındaki ilk JSON nesnesi; okunamazsa None (çağıran bir kez yeniden dener)."""
    m = re.search(r"\{.*?\}", raw, re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    verdict = _VERDICTS.get(str(data.get("karar", "")).strip().lower())
    if verdict is None:
        return None
    return verdict, str(data.get("gerekce", "")).strip()[:500]
