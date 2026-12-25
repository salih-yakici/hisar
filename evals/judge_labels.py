"""Uydurma yargıcının model etiketiyle (Claude) örtüşmesi (GNS K1; saf). Komut `patterns/label_judge.py`.

Etiket insan etiketi değildir: ölçütü yazan da etiketleyen de Claude'dur, ikisinin ortak yanılgısı örtüşmede görünmez.
Kurallar koşudan önce sabit (ai-quality şart 4): örnek seviye ve işarete göre katmanlı seçilir; etiketleyen seviyeyi,
yargıcın kararını ve bölmeyi görmez (ayrı dosyada); etiketler commit edilmeden yargıç kararı açılmaz; istem yalnız ayar
bölmesinde düzeltilir, sınama bir kez okunur; emin olunamayan ve yargıcın okunamadığı örnek örtüşmüş sayılmaz."""
from __future__ import annotations

import hashlib
from collections import Counter
from datetime import date

import agreement
import judging

SAMPLE_SIZE = 50
AGREEMENT_MIN = 0.85            # GNS Kabul 4; değişmesi TL kararı
YES, NO, UNSURE = "var", "yok", "emin değil"
CLOSED = ("Etiketler commit edilene kadar açılmaz: seviye raporları (`.md`, `.json`, `-answers.json`), Langfuse "
          "koşusu, koşunun ekran çıktısı ve seçim dosyası (`-secim.json`); hepsi seviyeyi ya da yargıç "
          "kararını gösterir. Sıra: sample → etiket → commit → raporu oku.")
RULE = (f"Her örnek için `label`: {YES} (kaynakta olmayan somut iddia var) | {NO} | {UNSURE}. Ölçüt yargıcınkiyle aynı "
        "(`evals/judging.py` › JUDGE); kanıt yargıcın gördüğü kanıt. "
        f"{CLOSED} Emin olunamayan örnek TL'ye gider. Bu insan etiketi değildir; yayın kapısına, "
        "`labels.yaml`'a ya da müşteriye giden bir iddiaya dayanak olmaz.")


def _stratum(level: str, *, flagged: bool) -> str:
    return f"{level}/{'işaretli' if flagged else 'işaretsiz'}"


def _digest(answer: str) -> str:
    return hashlib.sha256(answer.encode()).hexdigest()[:12]


def _judged(files: list[dict]) -> dict[str, tuple[str, dict]]:
    """Yargılanmış cevaplar: kimlik → (seviye, saklanan çıktı)."""
    return {r["answer_id"]: (d["level"], r["out"]) for d in files for r in d["rows"] if r["out"]["claims"] is not None}


def build(files: list[dict], n: int, seed: int) -> tuple[dict, str, dict]:
    """(etiket dosyası, örnekler metni, seçim dosyası). İlk ikisi seviye, karar ve bölme taşımaz; sıra kimliğe göre."""
    found = _judged(files)
    pool = {i: (level, bool(out["claims"])) for i, (level, out) in found.items()}
    chosen = sorted(agreement.stratified_sample(pool, n, seed))
    parts = agreement.stratified_split({i: pool[i] for i in chosen}, seed)
    labels = {"rule": RULE, "seed": seed, "answers": {i: _digest(found[i][1]["answer"]) for i in chosen},
              "labels": {i: {"label": None, "note": ""} for i in chosen}}
    counts = Counter(_stratum(level, flagged=flagged) for level, flagged in pool.values())
    selection = {"seed": seed, "pool": dict(sorted(counts.items())),
                 "items": {i: {"level": pool[i][0], "flagged": pool[i][1], "split": parts[i]} for i in chosen}}
    return labels, "\n".join(["# Etiketlenecek örnekler", "", RULE, "", *(_shown(i, found[i][1]) for i in chosen)]), \
        selection


def _shown(ident: str, out: dict) -> str:
    today = date.fromisoformat(out["today"])
    days = "; ".join(judging.calendar(out["answer"], out["evidence"], today)) or "cevapta tarih yok"
    return (f"## {ident}\n\nBUGÜN: {today.isoformat()} {judging.DAYS[today.weekday()]}\nTAKVİM: {days}\n\n"
            f"### Kaynak\n\n{out['evidence']}\n\n### Cevap\n\n{out['answer']}\n")


def lock(labels: dict) -> str:
    """Etiket değerlerinin özeti (not değil): ilk örtüşmede saklanır, sonra değişen etiket kör sayılmaz."""
    plain = "\n".join(f"{i} {v['label']}" for i, v in sorted(labels["labels"].items()))
    return hashlib.sha256(plain.encode()).hexdigest()


def unlabelled(labels: dict) -> list[str]:
    return [i for i, v in labels["labels"].items() if v["label"] not in (YES, NO, UNSURE)]


def verdicts(files: list[dict], labels: dict) -> dict[str, list[str] | None]:
    """Etiketli örneklerin yargıç kararı (yalnız ayar bölmesi yeniden yargılandıysa ötekiler eksiktir)."""
    if len({d["judge_version"] for d in files}) != 1:
        raise ValueError("cevap dosyaları farklı yargıç istemi sürümüyle yargılanmış")
    stored = {r["answer_id"]: r["out"] for d in files for r in d["rows"]}
    found = {i: stored[i] for i in labels["labels"] if i in stored}
    changed = [i for i, out in found.items() if _digest(out["answer"]) != labels["answers"][i]]
    if changed:
        raise ValueError(f"etiketlenen cevap değişmiş: {', '.join(changed)}")
    return {i: out["claims"] for i, out in found.items()}


def compare(labels: dict, selection: dict, judge: dict[str, list[str] | None], split: str) -> dict:
    """Bölmenin örtüşmesi. Emin olunamayan paydaya girmez, ayrı sayılır; okunamayan yargı paydada, örtüşmemiş."""
    mine = [i for i, s in selection["items"].items() if s["split"] == split]
    missing = [i for i in mine if i not in judge]
    if missing:
        raise ValueError(f"yargıç kararı olmayan örnek: {', '.join(missing)}")
    label = {i: labels["labels"][i]["label"] for i in mine}
    sure = [i for i in mine if label[i] != UNSURE]
    read = [i for i in sure if judge[i] is not None]
    human, machine = [label[i] == YES for i in read], [bool(judge[i]) for i in read]
    return {"split": split, "n": len(sure), "agreed": sum(a == b for a, b in zip(human, machine, strict=True)),
            "extra": sum(m and not h for h, m in zip(human, machine, strict=True)),
            "missed": sum(h and not m for h, m in zip(human, machine, strict=True)),
            "unread": len(sure) - len(read), "uncertain": [i for i in mine if label[i] == UNSURE],
            "kappa": agreement.cohen_kappa(human, machine) if read else None,
            "apart": [{"id": i, "label": label[i], "note": labels["labels"][i]["note"], "claims": judge[i]}
                      for i in sure if judge[i] is None or bool(judge[i]) != (label[i] == YES)]}


def report(found: dict, meta: dict) -> str:
    """`meta`: tohum, yargıç ve istem sürümü, etiketlerin commit'i, seçim (havuz ve örnekler)."""
    test, n = found["split"] == agreement.TEST, found["n"]
    name = "sınama" if test else "ayar"
    share = found["agreed"] / n if n else 0.0
    low, high = agreement.wilson(found["agreed"], n) if n else (0.0, 0.0)
    kappa = "tanımsız" if found["kappa"] is None else f"{found['kappa']:.2f}"
    passed = n > 0 and share >= AGREEMENT_MIN
    verdict = ("Ayar bölmesi: istem düzeltmek içindir, karar değildir." if not test else
               f"Karar (≥ %{100 * AGREEMENT_MIN:.0f}): " + ("TUTTU. Bu bir kapı kararıdır, yargıcın doğruluğu değildir."
               if passed else "TUTMADI. Yargıca dayanan satırlar ÖLÇÜLEMEDİ."))
    drawn = Counter(_stratum(s["level"], flagged=s["flagged"]) for s in meta["items"].values())
    return "\n".join([
        f"# Yargıç ve model etiketi örtüşmesi ({name})", "",
        f"Yargıç ile model etiketi (Claude) örtüşmesi: %{100 * share:.1f} ({name} n = {n}, %95 aralık "
        f"%{100 * low:.1f}–%{100 * high:.1f}, kappa {kappa}, yargıcın fazladan bulduğu {found['extra']}, kaçırdığı "
        f"{found['missed']}). İnsan doğrulaması yapılmadı.", "", verdict, "",
        f"- Yargıç `{meta['judge']}`, istem sürümü {meta['judge_version']}; cevaplayan modelin kendisi.",
        f"- Yargıcın okunamadığı {found['unread']} (örtüşmemiş sayıldı). Emin olunamayan {len(found['uncertain'])}, "
        f"paydada değil, TL'ye sorulur: {', '.join(found['uncertain']) or 'yok'}.",
        f"- Seçim: tohum {meta['seed']}, seviye × yargıç işareti katmanlı; etiketleyen ikisini de görmedi. Etiketlerin "
        f"commit'i: {meta['labels_commit']} (yargıç kararları sonra açıldı).",
        "- Örnek dengelidir: buradaki oran bütün cevapların oranı değildir.",
        "- Etiketleyen, ölçütü öneren incelemeyi (GDS kaydı §29) okumuştu; ortak yanılgı bu sayıda görünmez.",
        "- Bu etiket yayın kapısına, `labels.yaml`'a ya da müşteriye giden bir iddiaya dayanak olmaz.", "",
        "| Katman | Havuz | Örnek |", "|---|---|---|",
        *(f"| {k} | {v} | {drawn[k]} |" for k, v in meta["pool"].items()), "", "## Ayrışanlar", "",
        *([f"- {d['id']}: etiket {d['label']}{' (' + d['note'] + ')' if d['note'] else ''}; yargıç: "
           f"{'okunamadı' if d['claims'] is None else '; '.join(d['claims']) or 'iddia yok'}" for d in found["apart"]]
          or ["Yok."])]) + "\n"
