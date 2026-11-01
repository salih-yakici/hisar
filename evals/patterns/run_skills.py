"""Skill seçimi ölçümü (KA, docs/planlar/KA.md): gerçek model + gerçek motor; 20 skill'li asistan, sentetik set.

Ölçülen: doğru skill yüklendi mi, ilgisiz soruda skill yüklenmedi mi, koşu jetonu (6 skill'li aynı asistanla
karşılaştırma). Yanlış seçim çıkarsa anlamsal skill seçimi ayrı plandır. Özet evals/reports/<tarih>-patterns-skills.md.
"""
from __future__ import annotations

import argparse
import asyncio
import sys
import uuid
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend"))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import engine_bench  # noqa: E402
import httpx  # noqa: E402
import run_eval  # noqa: E402

from modules.inference.adapters.toml_catalog import catalog  # noqa: E402
from modules.studio.contract import Skill  # noqa: E402

ASSISTANT = "Sen kurumun BT asistanısın. Kısa ve net cevap ver. İşe uygun skill varsa önce onu yükle."
TOPICS = {
    "jql-writing": ("JQL yazımı", "Jira'da JQL sorgusu yazarken ve arama filtresi kurarken."),
    "change-request": ("Değişiklik talebi", "Acil ya da olağan değişiklik talebi belgesi hazırlarken."),
    "vulnerability-impact": ("Zafiyet etkisi", "CVE bülteninin envantere etkisini analiz ederken."),
    "pdf-report": ("PDF rapor", "Sonucu biçimli PDF rapor olarak üretirken."),
    "excel-table": ("Excel tablosu", "Veriyi formüllü Excel tablosuna dökerken."),
    "incident-review": ("Olay incelemesi", "Kesinti sonrası kök neden ve olay inceleme belgesi yazarken."),
    "user-announcement": ("Kullanıcı duyurusu", "Çalışanlara bakım ve kesinti duyurusu yazarken."),
    "firewall-rule": ("Güvenlik duvarı kuralı", "Güvenlik duvarı kural talebini değerlendirirken."),
    "ad-account": ("AD hesabı", "Active Directory hesap açma, kapatma ve yetki işlemlerinde."),
    "backup-check": ("Yedek denetimi", "Yedekleme işlerinin sonuçlarını ve geri dönüş testini denetlerken."),
    "license-count": ("Lisans sayımı", "Yazılım lisansı sayımı ve maliyet karşılaştırmasında."),
    "server-capacity": ("Sunucu kapasitesi", "CPU, bellek ve disk kapasite planlamasında."),
    "log-analysis": ("Log analizi", "Sunucu ve uygulama loglarını analiz edip örüntü bulurken."),
    "vendor-compare": ("Üretici karşılaştırma", "BT ürün ve teklif karşılaştırma tablosu hazırlarken."),
    "kvkk-check": ("KVKK denetimi", "Bir süreçte kişisel veri ve KVKK uyumunu denetlerken."),
    "onboarding": ("İşe giriş", "Yeni çalışan için BT hazırlık listesi çıkarırken."),
    "meeting-notes": ("Toplantı notu", "Toplantı notlarını karar ve aksiyonlara ayırırken."),
    "dns-change": ("DNS değişikliği", "DNS kaydı değişikliğini planlarken ve doğrularken."),
    "certificate-renewal": ("Sertifika yenileme", "TLS sertifikası süre takibi ve yenilemesinde."),
    "network-diagram": ("Ağ şeması", "Ağ topolojisini metin ya da şema olarak anlatırken."),
}
SKILLS = {slug: Skill(slug, name, "BT", description, f"{name} için adım adım çalış.", kind="task")
          for slug, (name, description) in TOPICS.items()}
FEW = tuple(list(SKILLS)[:6])
CASES = (
    ("SCRUM projesinde son bir haftada açılan hataları bulan JQL yaz.", "jql-writing"),
    ("Ankara güvenlik duvarı yükseltmesi için acil değişiklik talebi hazırla.", "change-request"),
    ("Dün gece 40 dakikalık kesintinin olay inceleme belgesini yaz.", "incident-review"),
    ("Yarınki VPN bakımı için çalışanlara duyuru yaz.", "user-announcement"),
    ("Yeni başlayan iki çalışan için BT hazırlık listesi çıkar.", "onboarding"),
    ("Bu ay süresi dolacak TLS sertifikalarını nasıl takip ederiz?", "certificate-renewal"),
    ("Geri dönüş testi için yedekleme sonuçlarını nasıl denetleyelim?", "backup-check"),
    ("hisarportal için DNS kaydını değiştireceğiz, planını çıkar.", "dns-change"),
    ("Merhaba, teşekkürler.", None),
)


def picked(steps: list[str]) -> list[str]:
    by_name = {name: slug for slug, (name, _) in TOPICS.items()}
    return [by_name.get(s.removeprefix("skill:"), s) for s in steps if s.startswith("skill:")]


def correct(chosen: list[str], expected: str | None) -> bool:
    return not chosen if expected is None else expected in chosen


async def run_once(http, key: str, model: str, context: int, selected: tuple[str, ...]) -> list[dict]:
    rows = []
    for question, expected in CASES:
        if expected is not None and expected not in selected:
            continue
        out = await engine_bench.run_skill_turn(http, key, model, context, run_eval.LIMITS, ASSISTANT, question,
                                                SKILLS, selected)
        chosen = picked(out["steps"])
        rows.append({"q": question, "expected": expected, "chosen": chosen, "ok": correct(chosen, expected),
                     "tokens": out["tokens"], "error": out["error"]})
    return rows


def report(many: list[list[dict]], few: list[list[dict]], model: str) -> str:
    lines = [f"# Skill seçimi ölçümü (KA) — {date.today().isoformat()}", "",
             f"Model: `{model}`. Tekrar {len(many)}.", "",
             "| Asistan | Doğru | Ortalama jeton | Hata |", "|---|---|---|---|"]
    for label, runs in ((f"{len(SKILLS)} skill", many), (f"{len(FEW)} skill", few)):
        rows = [r for run in runs for r in run]
        lines.append(f"| {label} | {sum(r['ok'] for r in rows)}/{len(rows)} | "
                     f"{sum(r['tokens'] for r in rows) // max(1, len(rows))} | {sum(bool(r['error']) for r in rows)} |")
    lines += ["", f"## {len(SKILLS)} skill: yanlış seçimler", ""]
    wrong = [r for run in many for r in run if not r["ok"]]
    lines += [f"- {r['q']} → beklenen {r['expected'] or 'yok'}, yüklenen {', '.join(r['chosen']) or 'yok'}"
              + (f" (sorun: {r['error']})" if r["error"] else "") for r in wrong] or ["Yok."]
    return "\n".join(lines) + "\n"


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-r", type=int, default=3, help="tekrar sayısı")
    args = ap.parse_args()
    s = run_eval.EvalSettings()
    if not s.litellm_master_key:
        print("LITELLM_MASTER_KEY gerekli (infra/.env)", file=sys.stderr)
        return 2
    cat = catalog(s.models_file, s.model_backend)
    model, context = cat.name("strong"), cat.model("strong").context
    many, few = [], []
    async with httpx.AsyncClient(base_url=s.litellm_base_url, timeout=600) as http:
        r = await http.post("/key/generate", headers={"Authorization": f"Bearer {s.litellm_master_key}"}, json={
            "key_alias": f"eval/skills-{uuid.uuid4().hex[:8]}", "duration": "6h", "models": [model],
            "metadata": {"purpose": "eval"}})
        r.raise_for_status()
        key, token = r.json()["key"], r.json().get("token") or r.json()["key"]
        try:
            for i in range(args.r):
                many.append(await run_once(http, key, model, context, tuple(SKILLS)))
                few.append(await run_once(http, key, model, context, FEW))
                print(f"[{i + 1}/{args.r}] {len(SKILLS)} skill doğru {sum(x['ok'] for x in many[-1])}/{len(many[-1])}",
                      flush=True)
        finally:
            await http.post("/key/delete", headers={"Authorization": f"Bearer {s.litellm_master_key}"},
                            json={"keys": [token]})
    run_eval.REPORTS.mkdir(exist_ok=True)
    out = run_eval.REPORTS / f"{date.today().isoformat()}-patterns-skills.md"
    out.write_text(report(many, few, model), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
