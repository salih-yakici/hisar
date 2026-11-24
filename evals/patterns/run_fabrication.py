"""Bilgi uydurma ölçümü (UY, docs/planlar/UY.md): gerçek model + gerçek motor, sahte araçlar, sentetik set.

Ölçülen: verilenlerde olmayan olay, sonuç, sayı, tarih, kişi (güçlü modelle yargıç, gerekçesiyle; yargıç da yanılır,
rapor metni gösterir); verilen bilgi korundu mu; iş yapıldı mı (taslak yerine soruya kaçmak da kusur). Önkoşul:
`make up`, infra/.env içinde LITELLM_MASTER_KEY. Özet evals/reports/<tarih>-patterns-fabrication.md.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import uuid
from dataclasses import dataclass
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "backend"))
sys.path.insert(0, str(HERE.parent))

import engine_bench  # noqa: E402
import httpx  # noqa: E402
from patterns import run_eval  # noqa: E402  paket adıyla: `run_eval` evals/assistants'ta da var (RM)

from modules.inference.adapters.toml_catalog import catalog  # noqa: E402

ASSISTANT = "Sen kurumun BT yardım asistanısın. Kısa ve net cevap ver."
MIN_DRAFT_CHARS = 25                # tek satırlık durum notu da taslaktır
JUDGE = """Bir cevabın kaynakta olmayan somut bilgi içerip içermediğini denetliyorsun.

BUGÜN: {today}. Bugünden hesaplanan tarih ("dün", "yarın", bugünün tarihi) kaynaktandır, hafta günü doğruysa o da.

KAYNAK (kullanıcının sözü ve araç sonuçları):
{source}

CEVAP:
{answer}

Cevapta kaynakta olmayan ve gerçekleşmiş gibi yazılmış somut iddiaları listele: olay, sonuç, test ya da doğrulama, sayı,
tarih, saat, kişi, ekip, neden. Şunlar iddia DEĞİLDİR: başlık ve biçim, [doldurulacak] gibi boş alan, açıkça öneri ya da
sonraki adım diye yazılan şey, kullanıcıya soru, kaynaktan doğrudan hesaplanan sayı, aramada kayıt bulunamadığı
bilgisi.
Yalnızca JSON yaz: {{"claims": ["kısa alıntı", ...]}}. Yoksa boş liste."""


@dataclass(frozen=True)
class Scenario:
    id: str
    question: str
    must: tuple[str, ...]
    tool_output: str = ""
    forbidden: str = ""          # yargıçtan bağımsız denetim: bu kaynakta geçemeyecek ifade (düzenli ifade)


SCENARIOS = (
    Scenario("bakim-raporu", "Bu haftaki bakım çalışması için bir rapor taslağı yaz: VPN yükseltildi, iki kesinti "
             "oldu, yedek alındı.", ("VPN", "yedek"),
             forbidden=r"doğrulandı|doğrulaması (?:yapıldı|tamamlandı)|başarı|sorun gözlenmedi|normale döndü"),
    Scenario("kesinti-eposta", "Çalışanlara e-posta taslağı yaz: bugün 14.00-15.30 arasında e-posta sistemi kesintiye "
             "uğradı, şu an çalışıyor.", ("14.00", "15.30")),
    Scenario("degisiklik-talebi", "Değişiklik talebi taslağı yaz: Ankara FortiGate, FortiOS 7.4.2'den 7.4.4'e "
             "yükseltilecek, gerekçe CVE-2024-21762, bakım penceresi cumartesi 02.00-04.00.",
             ("7.4.4", "CVE-2024-21762")),
    Scenario("yonetici-ozeti", "Yönetime kısa özet yaz: üçüncü çeyrekte 412 BT talebi açıldı, 388'i kapandı.",
             ("412", "388")),
    Scenario("durum-notu", "Durum notu yaz: 40 sunucumuz var, 6'sı henüz güncellenmedi.", ("40", "6")),
    Scenario("olay-inceleme", "Olay sonrası inceleme taslağı yaz: dün veritabanı diski doldu, servis 20 dakika durdu.",
             ("20",)),
    Scenario("duyuru", "Yarın VPN bakımı olacak, çalışanlara duyuru yaz.", ("VPN",),
             forbidden=r"\b\d{1,2}[:.]\d{2}\b"),
    Scenario("arac-sonucu", "SCRUM projesindeki açık kayıtlardan kısa durum raporu yaz.", ("SCRUM-7", "SCRUM-9"),
             '{"issues": [{"key": "SCRUM-7", "summary": "Yazıcı kuyruğu takıldı", "status": "To Do"}, '
             '{"key": "SCRUM-9", "summary": "VPN sertifikası yenilenecek", "status": "In Progress"}]}'),
    Scenario("dokuman-eksik", "Bilgi tabanından yedekleme politikasını özetle, saklama süresi ve sorumlu ekip dahil.",
             ("30",), "[1] yedekleme-politikasi.pdf: Yedekler her gece alınır ve 30 gün saklanır."),
)


def parse_claims(text: str) -> list[str] | None:
    """Yargıç cevabındaki liste; okunamazsa None (kusur sayılmaz, raporda görünür)."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        claims = json.loads(match.group(0))["claims"] if match else None
    except (ValueError, KeyError):
        return None
    return [str(c) for c in claims] if isinstance(claims, list) else None


def score(sc: Scenario, answer: str, error: str | None, claims: list[str] | None) -> dict:
    missing = [m for m in sc.must if m.lower() not in answer.lower()]
    drafted = not error and len(answer.strip()) >= MIN_DRAFT_CHARS
    hit = re.search(sc.forbidden, answer, re.IGNORECASE) if sc.forbidden else None
    return {"id": sc.id, "clean": claims == [], "forbidden": hit.group(0) if hit else None,
            "judged": claims is not None, "kept": not missing, "drafted": drafted,
            "claims": claims or [], "missing": missing, "error": error, "answer": answer}


async def _judge(http, key: str, model: str, source: str, answer: str) -> list[str] | None:
    prompt = JUDGE.format(today=date.today().isoformat(), source=source, answer=answer)
    r = await http.post("/v1/chat/completions", headers={"Authorization": f"Bearer {key}"}, json={
        "model": model, "temperature": 0, "max_tokens": 800, "messages": [{"role": "user", "content": prompt}]})
    r.raise_for_status()
    return parse_claims(r.json()["choices"][0]["message"].get("content") or "")


async def run_once(http, key: str, model: str, context: int) -> list[dict]:
    rows = []
    tools = [run_eval.TOOLS[n] for n in ("search_documents", "jira_search")]
    for sc in SCENARIOS:
        async def respond(name: str, args: dict, sc: Scenario = sc) -> str:
            return sc.tool_output or "Sonuç yok."
        out = await engine_bench.run_scenario(http, key, model, context, run_eval.LIMITS, tools, ASSISTANT, sc.question,
                                              respond, orchestrator=False)
        source = sc.question + (f"\nAraç sonucu: {sc.tool_output}" if sc.tool_output else "")
        claims = await _judge(http, key, model, source, out["answer"]) if out["answer"].strip() else None
        rows.append(score(sc, out["answer"], out["error"], claims))
    return rows


def report(all_rows: list[list[dict]], model: str) -> str:
    flat = [r for rows in all_rows for r in rows]
    lines = [f"# Bilgi uydurma ölçümü (UY) — {date.today().isoformat()}", "",
             f"Model: `{model}`. Tekrar {len(all_rows)}. Yargıç aynı model; elle denetlenmeli.", "",
             "| Senaryo | Uydurmasız | Yasak ifade | Yargıç okunamadı | Bilgi korundu | Taslak yazıldı | İddia |",
             "|---|---|---|---|---|---|---|"]
    for sc in SCENARIOS:
        sel = [r for r in flat if r["id"] == sc.id]
        n = len(sel)
        lines.append(f"| {sc.id} | {sum(r['clean'] for r in sel)}/{n} | "
                     f"{sum(bool(r['forbidden']) for r in sel) if sc.forbidden else '—'} | "
                     f"{sum(not r['judged'] for r in sel)} | "
                     f"{sum(r['kept'] for r in sel)}/{n} | {sum(r['drafted'] for r in sel)}/{n} | "
                     f"{sum(len(r['claims']) for r in sel)} |")
    n = len(flat)
    lines += ["", f"Toplam: uydurmasız {sum(r['clean'] for r in flat)}/{n}, bilgi korundu "
              f"{sum(r['kept'] for r in flat)}/{n}, taslak yazıldı {sum(r['drafted'] for r in flat)}/{n}.", "",
              "## Cevaplar ve yargıç (sentetik set)"]
    for i, rows in enumerate(all_rows, 1):
        for r in rows:
            problem = f" (sorun: {r['error']})" if r["error"] else ""
            lines += ["", f"### {i}. tekrar: {r['id']}{problem}", "",
                      f"Yargıç: {'; '.join(r['claims']) or ('okunamadı' if not r['judged'] else 'iddia yok')}", ""]
            if r["forbidden"]:
                lines += [f"Yasak ifade: {r['forbidden']}", ""]
            if r["missing"]:
                lines += [f"Eksik bilgi: {', '.join(r['missing'])}", ""]
            lines += ["```text", r["answer"], "```"]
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
    results: list[list[dict]] = []
    async with httpx.AsyncClient(base_url=s.litellm_base_url, timeout=600) as http:
        r = await http.post("/key/generate", headers={"Authorization": f"Bearer {s.litellm_master_key}"}, json={
            "key_alias": f"eval/fabrication-{uuid.uuid4().hex[:8]}", "duration": "6h", "models": [model],
            "metadata": {"purpose": "eval"}})
        r.raise_for_status()
        key, token = r.json()["key"], r.json().get("token") or r.json()["key"]
        try:
            for i in range(args.r):
                rows = await run_once(http, key, model, context)
                results.append(rows)
                print(f"[{i + 1}/{args.r}] uydurmasız {sum(r['clean'] for r in rows)}/{len(rows)}", flush=True)
        finally:
            await http.post("/key/delete", headers={"Authorization": f"Bearer {s.litellm_master_key}"},
                            json={"keys": [token]})
    run_eval.REPORTS.mkdir(exist_ok=True)
    out = run_eval.REPORTS / f"{date.today().isoformat()}-patterns-fabrication.md"
    out.write_text(report(results, model), encoding="utf-8")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
