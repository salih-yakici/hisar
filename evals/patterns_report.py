"""İş biçimi ölçümünün (AM1, `evals/patterns/run_eval.py`) Markdown raporu. Kütüphane: giriş noktası yok."""
from __future__ import annotations

from datetime import UTC, datetime

from team_eval import rate


def report(rows: list[dict], tasks: list[list[dict]], chats: list[dict], model: str, room: int, repeats: int,
           elapsed: float, path: str = "base", *, max_turns: int, hints: tuple[str, ...]) -> str:
    """AM1 özeti: biçim tablosu, jeton dağılımı, senaryolar, uzun görev ve uzun sohbet. `hints`: iç düzeltme ipucu."""
    lines = [f"# İş biçimi ölçümü (AM1) — {datetime.now(UTC).date().isoformat()}", "",
             f"Model: `{model}` (strong). Yol: {path}. Bağlam bütçesi {room} jeton, tur sınırı "
             f"{max_turns}, tekrar {repeats}. Süre: {elapsed / 60:.1f} dk.", "",
             "| Biçim | Geçti | Sıra doğru | Yasak araç | Eksik araç | Eksik bilgi | Ort. adım | Ort. jeton "
             "| Ort. süre |", "|---|---|---|---|---|---|---|---|---|"]
    kinds = sorted({r["kind"] for r in rows})
    for kind in [*kinds, "toplam"]:
        sel = rows if kind == "toplam" else [r for r in rows if r["kind"] == kind]
        n = max(1, len(sel))
        lines.append(f"| {kind} | {rate(sel, 'passed')} | {rate(sel, 'order_ok')} | "
                     f"{sum(1 for r in sel if r['forbidden'])} | {sum(1 for r in sel if r['missing_tools'])} | "
                     f"{sum(1 for r in sel if r['missing_facts'])} | {sum(r['steps'] for r in sel) / n:.1f} | "
                     f"{sum(r['tokens'] for r in sel) / n:.0f} | {sum(r['seconds'] for r in sel) / n:.1f} sn |")
    lines += ["", "## Jetonun dağılımı (çağrı başına, tahmini)", "",
              "| Biçim | Model çağrısı (senaryo başına) | Alt görev | Sistem | Araç şeması | İletiler |",
              "|---|---|---|---|---|---|"]
    for kind in [*kinds, "toplam"]:
        sel = rows if kind == "toplam" else [r for r in rows if r["kind"] == kind]
        n = max(1, len(sel))
        lines.append(f"| {kind} | {sum(r['model_calls'] for r in sel) / n:.1f} | "
                     f"{sum(r.get('subtasks', 0) for r in sel) / n:.1f} | "
                     f"{sum(r['system_tokens'] for r in sel) // n} | {sum(r['tool_tokens'] for r in sel) // n} | "
                     f"{sum(r['message_tokens'] for r in sel) // n} |")
    lines += ["", "## Senaryolar", "", "| Senaryo | Geçti | Araçlar (ilk koşu) | Sorun |", "|---|---|---|---|"]
    for sid in dict.fromkeys(r["id"] for r in rows):
        sel = [r for r in rows if r["id"] == sid]
        problems = sorted({p for r in sel for p in (
            [f"yasak: {', '.join(r['forbidden'])}"] if r["forbidden"] else []) + (
            [f"eksik araç: {', '.join(r['missing_tools'])}"] if r["missing_tools"] else []) + (
            [f"eksik argüman: {', '.join(r['missing_args'])}"] if r["missing_args"] else []) + (
            [f"eksik bilgi: {', '.join(r['missing_facts'])}"] if r["missing_facts"] else []) + (
            ["sıra"] if not r["order_ok"] else []) + (["soru sormadı"] if r["asked"] is False else []) + (
            [f"hata: {r['error']}"] if r["error"] else [])})
        lines.append(f"| {sid} | {rate(sel, 'passed')} | {' → '.join(sel[0]['tools']) or '—'} | "
                     f"{'; '.join(problems) or '—'} |")
    lines += ["", f"Cevaba yansıyan iç uyarı (\"{', '.join(hints)}\"): {rate(rows, 'leaked')}."]
    errored = [r for r in rows if r.get("diagnosis")]
    if errored:
        lines += ["", "## Hata tanısı (içeriksiz)", ""]
        lines += [f"- **{r['id']}** ({r['error']}): {r['diagnosis']}" for r in errored]
    failed = [r for r in rows if not r["passed"]]
    if failed:
        lines += ["", "## Kalanların cevabı (ilk koşular, puanın elle denetimi)", ""]
        for sid in dict.fromkeys(r["id"] for r in failed):
            r = next(x for x in failed if x["id"] == sid)
            lines.append(f"- **{sid}:** " + (" ".join(r["answer"].split()) or "(boş)"))
    if tasks:
        lines += ["", "## Uzun görev (ortak thread)", "",
                  "| Tekrar | Hata (context_too_long vb.) | Bilgi doğru (bozuk ilk koşu hariç) "
                  "| Jeton: 2. / 10. / son koşu |", "|---|---|---|---|"]
        for i, t in enumerate(tasks, 1):
            normal = [r for r in t if not r["bad"]]
            pick = [t[k]["max_call_tokens"] if k < len(t) else 0 for k in (1, 9, len(t) - 1)]
            errors = sorted({r["error"] for r in t if r["error"]})
            lines.append(f"| {i} | {sum(1 for r in t if r['error'])} ({', '.join(errors) or '—'}) | "
                         f"{rate(normal, 'fact')} | {' / '.join(map(str, pick))} |")
    if chats:
        n = len(chats)
        errors = sorted({c["error"] for c in chats if c["error"]})
        lines += ["", "## Uzun sohbet (gerçek motor, konuşma özeti)", "",
                  f"Erken verilen bilgi son soruda hatırlandı: {rate(chats, 'recalled')}; {chats[0]['turns']} turda "
                  f"özet (ort.): {sum(c['summaries'] for c in chats) / n:.1f}, özetin kapsadığı ileti (ort.): "
                  f"{sum(c['covered'] for c in chats) / n:.1f}, özetsiz düşen ileti (ort.): "
                  f"{sum(c['dropped'] for c in chats) / n:.1f}; hata: {', '.join(errors) or 'yok'}."]
    return "\n".join(lines) + "\n"
