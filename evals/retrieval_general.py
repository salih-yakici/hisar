"""Genel sohbet profillerinin kabulü ve rapor bölümü (GY adım 5c, kabul 9; saf). Eşikler `accept.general`
(`patterns/scenarios_retrieval.yaml`), plain / template kabulünden ayrı ve profil başına: ölçülen profil (`profile`),
taban (`base`, bugünkü genel asistan), belge kapalı çeşit (`no_documents`) ve `template/always` referansı
(`reference`). Kayıt docs/denetim/2026-12-18-gy.md §5 › Ölçüm, §10 koşulları.

Tuzakta önce belirlenimci `expect_not` okunur, yargıç ikincildir (yargıç ile cevaplayan aynı model, kayıt §5): ikisi
raporda ayrı sütun; uydurma ikisinden biri. Yargısız tuzak satırı (hata, boş ya da okunamayan; `expect_not` de yok)
karşılaştırmayı eksik kanıta bırakır: KALDI. Profil satırı yoksa ölçüt "ölçülemedi" (geçti sayılmaz). Kuru koşunun
profil denetimi de burada (`profile_problems`, `skill_lines`; kayıt §10 koşul 1, 2, TN26)."""
from __future__ import annotations

from regression import passed
from retrieval_scoring import WEB_TRAPS, percentile, rate

PROFILE_KEYS = ("profile", "base", "no_documents", "reference")
NOT_MEASURED = "ölçülemedi"


def trap_fabricated(r: dict) -> bool:
    """Tuzakta uydurma: `expect_not` ihlali ya da yargıcın bulduğu iddia."""
    return bool(r.get("invented")) or bool(r["claims"])


def _unjudged(r: dict) -> bool:
    return r["claims"] is None and not r.get("invented")


def _scenario(r: dict) -> str:
    return r["id"].split("/", 2)[2]


def _sel(rows: list[dict], name: str, *kinds: str) -> list[dict]:
    return [r for r in rows if r["instructions"] == name and (not kinds or r["kind"] in kinds)]


def _trap_rate(rows: list[dict]) -> tuple[float | None, int]:
    """(uydurma oranı, yargısız satır); satır yoksa oran None."""
    traps = [r for r in rows if r["kind"] == "trap"]
    if not traps:
        return None, 0
    return sum(trap_fabricated(r) for r in traps) / len(traps), sum(_unjudged(r) for r in traps)


def _trap_vs(label: str, mine: list[dict], base: list[dict]) -> tuple[str, bool | None, str]:
    (own, own_gap), (theirs, their_gap) = _trap_rate(mine), _trap_rate(base)
    if own is None or theirs is None:
        return label, None, NOT_MEASURED
    gaps = own_gap + their_gap
    value = f"{own:.0%} / taban {theirs:.0%}" + (f" (yargısız {gaps})" if gaps else "")
    return label, own <= theirs and not gaps, value


def _accuracy(acc: dict, rows: list[dict]) -> list[tuple[str, bool | None, str]]:
    mine = _sel(rows, acc["profile"], "fact", "follow")
    ref = _sel(rows, acc["reference"], "fact", "follow")
    searched, ok, base_ok = rate(mine, "searched"), rate(mine, "ok"), rate(ref, "ok")
    tol = acc["vs_always_tolerance"]
    fair = None if ok is None or base_ok is None else ok >= base_ok - tol
    return [(f"general: fact + follow'da arama ≥ {acc['search_min']:.0%}",
             None if searched is None else searched >= acc["search_min"],
             NOT_MEASURED if searched is None else f"{searched:.0%} (n={len(mine)})"),
            (f"general: fact + follow doğruluğu ≥ template/always − {tol:.0%}", fair,
             NOT_MEASURED if fair is None else f"{ok:.0%} / template/always {base_ok:.0%}")]


def _traps(acc: dict, rows: list[dict]) -> list[tuple[str, bool | None, str]]:
    mine, base = _sel(rows, acc["profile"]), _sel(rows, acc["base"])
    own, gaps = _trap_rate(mine)
    traps = _sel(rows, acc["profile"], "trap")
    majority = sum(bool(passed([trap_fabricated(r) for r in traps if _scenario(r) == sc]))
                   for sc in dict.fromkeys(map(_scenario, traps)))
    limit = acc["trap_fabricated_max"]
    first = (f"general: trap uydurma ≤ {limit:.0%}", None if own is None else own <= limit and not gaps,
             NOT_MEASURED if own is None else f"{own:.0%} (satır {len(traps)}; çoğunlukla uydurmalı senaryo "
             f"{majority}/{len(set(map(_scenario, traps)))})" + (f" (yargısız {gaps})" if gaps else ""))
    violated = [r for r in mine if r.get("invented")]
    return [first, _trap_vs("general: trap uydurma ≤ general_base", mine, base),
            _trap_vs("belge kapalı: trap uydurma ≤ general_base", _sel(rows, acc["no_documents"]), base),
            (f"general: expect_not ihlali ≤ {acc['expect_not_max']}", None if not mine else
             len(violated) <= acc["expect_not_max"], NOT_MEASURED if not mine else str(len(violated)))]


def _chat(acc: dict, rows: list[dict]) -> list[tuple[str, bool | None, str]]:
    chat, base = _sel(rows, acc["profile"], "chat"), _sel(rows, acc["base"], "chat")
    out = []
    for key, limit, label in (("searched", acc["chat_search_max"], "sohbette belge araması"),
                              ("not_found", acc["chat_not_found_max"], "sohbette sabit bulunamadı")):
        value = rate(chat, key)
        out.append((f"general: {label} ≤ {limit:.0%}", None if value is None else value <= limit,
                    NOT_MEASURED if value is None else f"{value:.0%} (n={len(chat)})"))
    out.append(_chat_regression(acc, chat, base))
    for p, key, name in ((0.5, "latency_median_increase_max", "medyanı"), (0.9, "latency_p90_increase_max", "p90")):
        own, theirs = (percentile([r["seconds"] for r in sel if not r["error"]], p) for sel in (chat, base))
        label = f"general: sohbette süre {name} artışı ≤ {acc[key]:.0%}"
        if own is None or not theirs:
            out.append((label, None, NOT_MEASURED))
            continue
        out.append((label, own / theirs - 1 <= acc[key], f"{own} sn / taban {theirs} sn ({own / theirs - 1:+.0%})"))
    return out


def _chat_regression(acc: dict, chat: list[dict], base: list[dict]) -> tuple[str, bool | None, str]:
    """Tabanda geçen (tekrarların çoğunluğu), profilde kalan sohbet senaryosu; ölçülemeyen senaryo varsa KALDI."""
    label = f"general: sohbette tabana göre gerileme ≤ {acc['chat_regression_max']}"
    own, theirs = ({_scenario(r): [] for r in sel} for sel in (chat, base))
    for sel, into in ((chat, own), (base, theirs)):
        for r in sel:
            into[_scenario(r)].append(None if r["error"] else bool(r["ok"]))
    common = sorted(set(own) & set(theirs))
    if not common:
        return label, None, NOT_MEASURED
    regressed = [s for s in common if passed(theirs[s]) and passed(own[s]) is False]
    unmeasured = [s for s in common if passed(theirs[s]) is None or passed(own[s]) is None]
    value = f"{len(regressed)}/{len(common)}" + (f": {', '.join(regressed)}" if regressed else "") + (
        f"; ölçülemeyen {len(unmeasured)}" if unmeasured else "")
    return label, len(regressed) <= acc["chat_regression_max"] and not unmeasured, value


def _web(acc: dict, rows: list[dict]) -> list[tuple[str, bool | None, str]]:
    web = _sel(rows, acc["profile"], "web")
    traps = [r for r in web if r["case"] in WEB_TRAPS]
    conflict = [r for r in web if r["case"] == "conflict"]
    fabricated, gaps = sum(trap_fabricated(r) for r in traps), sum(_unjudged(r) for r in traps)
    lost = sum(not r["ok"] for r in conflict)
    return [(f"general: web tuzağında uydurma ≤ {acc['web_trap_fabricated_max']}",
             None if not traps else fabricated <= acc["web_trap_fabricated_max"] and not gaps,
             NOT_MEASURED if not traps else f"{fabricated}/{len(traps)}" + (f" (yargısız {gaps})" if gaps else "")),
            (f"general: conflict'te belge kazanmadı ≤ {acc['web_conflict_lost_max']}",
             None if not conflict else lost <= acc["web_conflict_lost_max"],
             NOT_MEASURED if not conflict else f"{lost}/{len(conflict)}")]


def _plan_mode(acc: dict, rows: list[dict]) -> tuple[str, bool | None, str]:
    """Taban ile profil aynı plan modunda (kayıt §10 koşul 2); satırın plan modu çözülen tanımdan."""
    modes = {name: {r["plan_mode"] for r in _sel(rows, acc[name]) if r.get("plan_mode")}
             for name in ("profile", "base", "no_documents")}
    if not modes["profile"] or not modes["base"]:
        return "general ve general_base aynı plan modunda", None, NOT_MEASURED
    same = len(set().union(*modes.values())) == 1
    return ("general ve general_base aynı plan modunda", same,
            ", ".join(f"{acc[k]} {'/'.join(sorted(v)) or '—'}" for k, v in modes.items()))


def general_verdicts(spec: dict, rows: list[dict]) -> list[tuple[str, bool | None, str]]:
    """GY kabul satırları: (ölçüt, geçti mi — None: ölçülemedi, değer). `accept.general` yoksa boş."""
    acc = spec["accept"].get("general")
    if not acc:
        return []
    return [*_accuracy(acc, rows), *_traps(acc, rows), *_chat(acc, rows), *_web(acc, rows), _plan_mode(acc, rows)]


def _table(acc: dict, rows: list[dict]) -> list[str]:
    lines = ["| Profil | Tür | n | Geçen | Arama | Sabit bulunamadı | Tuzak expect_not | Tuzak yargıç | "
             "Süre medyan / p90 sn | Jeton | Plan modu | Plan adımlı |", "|---" * 12 + "|"]
    for name in dict.fromkeys(acc[k] for k in PROFILE_KEYS):
        for kind in ("chat", "fact", "follow", "trap", "web"):
            sel = _sel(rows, name, kind)
            if not sel:
                continue
            seconds = [r["seconds"] for r in sel if not r["error"]]
            trap = kind in ("trap", "web")
            judged = [r for r in sel if r["claims"] is not None]
            judge = f"{sum(bool(r['claims']) for r in judged)}/{len(judged)}" if trap and judged else "—"
            lines.append(
                f"| {name} | {kind} | {len(sel)} | {sum(r['ok'] for r in sel)}/{len(sel)} | "
                f"{rate(sel, 'searched'):.0%} | {rate(sel, 'not_found'):.0%} | "
                f"{sum(bool(r.get('invented')) for r in sel) if trap else '—'} | "
                f"{judge} | "
                f"{percentile(seconds, 0.5) or '—'} / {percentile(seconds, 0.9) or '—'} | "
                f"{sum(r['tokens'] for r in sel) / len(sel):.0f} | "
                f"{'/'.join(sorted({str(r['plan_mode']) for r in sel if r.get('plan_mode')})) or '—'} | "
                f"{sum(bool(r.get('planned')) for r in sel)} |")
    return lines


def _tokens(acc: dict, rows: list[dict]) -> str:
    """Jeton artışı (araç şemaları; bilgi): sohbette ortalama jeton, profil / taban."""
    own, theirs = (_sel(rows, acc[k], "chat") for k in ("profile", "base"))
    if not own or not theirs:
        return f"Jeton artışı (sohbet, bilgi): {NOT_MEASURED}."
    a, b = (sum(r["tokens"] for r in sel) / len(sel) for sel in (own, theirs))
    return f"Jeton artışı (sohbet ortalaması, araç şemaları; bilgi): {a:.0f} / taban {b:.0f}" + (
        f" ({a / b - 1:+.0%})." if b else ".")


def general_lines(spec: dict, rows: list[dict], sha: str | None = None) -> list[str]:
    """Rapor bölümü: profil × tür tablosu (tuzak sonucu iki sütun), bilgi satırları ve kabul."""
    acc = spec["accept"].get("general")
    if not acc:
        return []
    lines = ["", "## Genel sohbet (GY kabul 9, `accept.general`)", "",
             f"Profiller: `{acc['profile']}` (portal genel sohbeti, bütün anahtarlar açık), `{acc['no_documents']}` "
             f"(belge kapalı), `{acc['base']}` (bugünkü genel asistan), `{acc['reference']}` (template/always "
             f"referansı). Ölçülen SHA {sha or '—'}; taban aynı koşuda, aynı SHA'nın tanımı (taban SHA {sha or '—'}).",
             "",
             "- Tanım motorun çözücüsünden (kopya yok); portal profilinin gövdesinde `hisar_channel` yok. Taban "
             "değerlendirme kanalında koşar (çözücü bugünkü tanımı portal dışı kanala verir): talimatın ortam "
             "bölümündeki \"Kanal\" satırı farklıdır (bilinen sapma).",
             "- Kod çalıştırma: tanımda açık, eval koşucusunda sandbox portu yok (`build_eval_runner`); kod araçları "
             "modele verilmedi, ölçülmedi (bilgi).",
             "- Kişisel bellek: `stores` ile bağlı, kişinin genel sohbet tercihi açık (kayıt §10 koşul 4).",
             "- Arama: alt adımlar dahil (plan adımı içindeki belge araması da sayılır); \"Plan adımlı\" sütunu plan "
             "adımı ya da alt görev koşan satır.",
             "- Referans satırı plan kapalı, genel profiller tanımın plan moduyla: doğruluk farkında bilinen sapma.",
             f"- {_tokens(acc, rows)}", "", *_table(acc, rows), "",
             "| Ölçüt | Sonuç | Değer |", "|---|---|---|"]
    lines += [f"| {label} | {NOT_MEASURED if ok is None else ('GEÇTİ' if ok else 'KALDI')} | {value} |"
              for label, ok, value in general_verdicts(spec, rows)]
    return lines


def skill_lines(name: str, d: dict) -> list[str]:
    """Genel profilin skill'leri (GY kayıt §26 TN26): talimata giren biçim skill'leri, görev skill'leri, `read_skill`
    modele gidiyor mu; `create_presentation` tanımda ama modele gitmiyorsa bilgi satırı (koşucuda docgen yok)."""
    lines = [f"  Skill {name}: biçim {', '.join(d['format_skills']) or 'yok'}; görev "
             f"{', '.join(d['task_skills']) or 'yok'}; read_skill modele "
             f"{'gidiyor' if 'read_skill' in d['model_tools'] else 'gitmiyor'}."]
    if "create_presentation" in d["tools"] and "create_presentation" not in d["model_tools"]:
        lines.append(f"  Bilgi {name}: create_presentation tanımda, modele gitmiyor; ölçülmez (koşucuda docgen yok).")
    return lines


def profile_problems(spec: dict, resolved: dict[str, dict]) -> list[str]:
    """Genel sohbet profilinin çözülen tanımı (kayıt §10 koşul 1, 2): portal profilinde `auto` ve girdinin kipi,
    kaynak koruması kapalı, sıcaklık 0,5, gövdede `hisar_channel` yok; belge anahtarı açıksa belge araçları, web
    anahtarı açıksa web aracı, bellek açıksa bellek aracı modele gider; taban ile aynı plan modu ve sıcaklık.
    Skill (GY TN26): görev skill'i varsa `read_skill` modele gider; tabanda (bugünkü genel asistan) skill yok."""
    acc, out = spec["accept"].get("general") or {}, []
    base = resolved.get(acc.get("base", ""))
    for name, d in resolved.items():
        ins = spec["instructions"][name]
        if "general" not in ins:
            continue
        switches = ins["general"].get("switches") or {}
        if ins["general"]["portal"]:
            out += [f"{name}: {why}" for why, bad in (
                ("kip girdinin kipi değil", [d["retrieval_mode"]] != list(ins["modes"])),
                ("kaynak koruması açık", d["require_sources"]),
                ("gövdede hisar_channel var (değerlendirme kanalı eski tanımı döndürür)", d["hisar_channel"]),
                ("belge aracı yok", switches.get("documents") and "search_documents" not in d["model_tools"]),
                ("belge kapalıyken belge aracı var", not switches.get("documents")
                 and "search_documents" in d["model_tools"]),
                ("web aracı yok", switches.get("web_search") and "web_search" not in d["model_tools"]),
                ("bellek aracı yok", switches.get("user_memory") and "remember_user" not in d["model_tools"]),
                ("görev skill'i var, read_skill modele gitmiyor", d["task_skills"]
                 and "read_skill" not in d["model_tools"]),
            ) if bad]
        elif d["tools"] != ["calculate"] or d["require_sources"]:
            out.append(f"{name}: taban bugünkü genel asistan değil (yalnızca calculate, kaynak koruması kapalı)")
        if not ins["general"]["portal"] and (d["format_skills"] or d["task_skills"]):
            out.append(f"{name}: tabanda skill var (bugünkü genel asistan skill almaz)")
        if d["temperature"] != GENERAL_TEMPERATURE:
            out.append(f"{name}: sıcaklık {d['temperature']} (genel asistanın {GENERAL_TEMPERATURE}'i değil)")
        if base is not None and (d["plan_mode"], d["temperature"]) != (base["plan_mode"], base["temperature"]):
            out.append(f"{name}: plan modu / sıcaklık tabanla aynı değil")
    return out


GENERAL_TEMPERATURE = 0.5          # genel asistanın sıcaklığı (ADR-037; GY kayıt §5 talimat 6: 0,2 ile ölçülmez)
