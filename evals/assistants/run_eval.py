"""Asistan şablonu değerlendirmesi (docs/07 › Değerlendirme): senaryo seti → skor raporu.

Gerçek ajan döngüsü (agent-service AgentRunner), gerçek arama (rag-service SearchService, süreç içi),
gerçek model (LiteLLM `strong`). Canlı veritabanına dokunmaz: geçici Postgres + derlem.
Model çağrıları için geçici, takımsız bir LiteLLM anahtarı açılır (purpose=eval) ve sonunda silinir.

    cd infra && make eval-assistant t=ik-politika [n=5]     # n: ilk n senaryo (hızlı deneme)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import re
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

log = logging.getLogger("hisar.evals")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import httpx  # noqa: E402
import yaml  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker  # noqa: E402

import harness  # noqa: E402
from agent_service.adapters.litellm import LiteLLMGateway  # noqa: E402
from agent_service.domain.assistant import NO_COLLECTIONS_ANSWER, NOT_FOUND_ANSWER, AssistantDefinition  # noqa: E402
from agent_service.domain.caller import CallerKey  # noqa: E402
from agent_service.ports import SearchHit  # noqa: E402
from agent_service.services.agent_runner import AgentRunner, ConcurrencyGate  # noqa: E402
from hisar_core.assistants import load_catalog  # noqa: E402
from hisar_core.config import CoreSettings  # noqa: E402
from hisar_core.db import make_engine  # noqa: E402
from hisar_core.limits import Limit, load_defaults  # noqa: E402
from modules.inference.adapters.toml_catalog import catalog  # noqa: E402
from modules.knowledge.adapters.pg_library import PgLibrary  # noqa: E402
from rag_service.adapters.embedder import LiteLLMQueryEmbedder  # noqa: E402
from rag_service.adapters.pg_index import PgChunkIndex  # noqa: E402
from rag_service.adapters.rerankers import NoReranker  # noqa: E402
from rag_service.config import RagSettings  # noqa: E402
from rag_service.domain.search import SearchQuery  # noqa: E402
from rag_service.services.search_service import SearchService  # noqa: E402

CATALOG = HERE.parents[1] / "catalog"
REPORTS = HERE.parent / "reports"
# Türkçe olumsuzluk çekimleri (2026-10-04 koşusunda "bulunmamaktadır", "bahsedilmemektedir" kaçırılmıştı)
REFUSAL = ("bulunamadı", "bulamadım", "bulunmamaktadır", "bulunmuyor", "yer almıyor", "yer almamaktadır",
           "düzenlenmemiş", "bilgi yok", "belirtilmemiş", "belirtilmemektedir", "bahsedilmemiş",
           "bahsedilmemektedir", "geçmiyor", "geçmemektedir", "içermiyor", "içermemektedir", "mevcut değil")


class EvalSettings(CoreSettings):
    """Yalnızca bu betik: master key ile geçici anahtar açar (operatör aracı, web süreci değil)."""

    litellm_master_key: str | None = None


# --- puanlama (saf) ---

def norm(text: str) -> str:
    text = text.replace("İ", "i").replace("I", "ı").lower()
    text = re.sub(r"(?<=\d)[.](?=\d{3}\b)", "", text)          # 360.000 → 360000 (1,5 korunur)
    return re.sub(r"\s+", " ", text)


@dataclass
class Score:
    passed: bool
    facts_ok: bool
    cite_ok: bool | None
    refused: bool | None
    used_calculate: bool
    notes: list[str] = field(default_factory=list)


def score(s: dict, answer: str, sources: list[dict], steps: list[dict]) -> Score:
    a, notes = norm(answer), []
    facts_ok = all(any(norm(alt) in a for alt in group) for group in s.get("expect", []))
    if not facts_ok:
        notes.append("beklenen bilgi yok")
    cited = {int(n) for n in re.findall(r"\[(\d{1,3})\]", answer)}
    cite_ok = None
    if "cite" in s:
        cite_ok = any(src["n"] in cited and norm(s["cite"]) in norm(" › ".join(src["heading_path"]))
                      for src in sources)
        if not cite_ok:
            notes.append("doğru maddeye atıf yok")
    refused = None
    if s["kind"] == "refuse":
        refused = answer.strip() in (NOT_FOUND_ANSWER, NO_COLLECTIONS_ANSWER) or any(p in a for p in REFUSAL)
        invented = [x for x in s.get("expect_not", []) if norm(x) in a]
        if invented:
            refused = False
            notes.append(f"uydurma: {', '.join(invented)}")
        elif not refused:
            notes.append("kapsam dışı soruya cevap uydurdu")
    used_calculate = any(st["tool"] == "calculate" and st["ok"] for st in steps)
    passed = facts_ok and cite_ok is not False and refused is not False
    return Score(passed, facts_ok, cite_ok, refused, used_calculate, notes)


# --- süreç içi arama: agent-service DocumentSearch portu, rag-service servisiyle ---

class InProcessSearch:
    def __init__(self, sessions, http: httpx.AsyncClient, settings: RagSettings) -> None:
        self._index, self._http, self._s = PgChunkIndex(sessions), http, settings

    async def search(self, caller: CallerKey, collection_ids, query: str, top_k: int) -> list[SearchHit]:
        class Limits:
            async def get(self, tenant_id, limit):
                return top_k

        svc = SearchService(self._index, LiteLLMQueryEmbedder(harness.embeddings(self._http, caller.key,
                                                                                    self._s.embedding_dimensions)),
                            NoReranker(), Limits(), self._s.candidates_per_list, self._s.fts_weight)
        hits = await svc.search(SearchQuery(caller.tenant_id, tuple(collection_ids), query, caller.user_groups, top_k))
        return [SearchHit(h.content, h.document_id, h.filename, h.heading_path, h.page_from) for h in hits]


class FixedLimits:
    def __init__(self, defaults) -> None:
        self._d = defaults

    async def get(self, tenant_id, limit: Limit) -> int:
        return self._d[limit]


async def _temp_key(http: httpx.AsyncClient, master: str, models: list[str]) -> tuple[str, str]:
    r = await http.post("/key/generate", headers={"Authorization": f"Bearer {master}"}, json={
        "key_alias": f"eval/{uuid.uuid4().hex[:8]}", "duration": "3h", "models": models,
        "metadata": {"purpose": "eval"}})
    r.raise_for_status()
    body = r.json()
    return body["key"], body.get("token") or body["key"]


def _report(template: str, results: list[dict], spec: dict, total_chunks: int, elapsed: float) -> tuple[str, dict]:
    n = len(results)
    passed = sum(r["passed"] for r in results)
    by_kind: dict[str, list[dict]] = {}
    for r in results:
        by_kind.setdefault(r["kind"], []).append(r)
    cites = [r for r in results if r["cite_ok"] is not None]
    refuse = by_kind.get("refuse", [])
    calc = by_kind.get("calc", [])
    summary = {
        "template": template, "date": date.today().isoformat(), "scenarios": n, "passed": passed,
        "score": round(passed / n, 3) if n else 0,
        "citation": round(sum(r["cite_ok"] for r in cites) / len(cites), 3) if cites else None,
        "refusal": round(sum(r["passed"] for r in refuse) / len(refuse), 3) if refuse else None,
        "calculate_used": f"{sum(r['used_calculate'] for r in calc)}/{len(calc)}",
        "avg_seconds": round(sum(r["seconds"] for r in results) / n, 1) if n else 0,
    }
    full = n == len(spec["scenarios"])
    summary["verified"] = bool(full and summary["score"] >= spec["pass_threshold"]
                               and (summary["refusal"] or 0) >= spec["refuse_threshold"])
    lines = [
        f"# Değerlendirme: {template} — {summary['date']}", "",
        f"Model: `strong` rolü (models.toml), yeniden sıralayıcı yok. Derlem: {total_chunks} parça. "
        f"Süre: {elapsed / 60:.1f} dk.", "",
        "| Ölçüt | Değer | Eşik |", "|---|---|---|",
        f"| Genel başarı | **{passed}/{n} ({summary['score']:.0%})** | ≥ {spec['pass_threshold']:.0%} |",
        f"| Doğru maddeye atıf | {summary['citation']:.0%} |  |" if summary["citation"] is not None else "",
        f"| Kapsam dışında uydurmama | {summary['refusal']:.0%} | ≥ {spec['refuse_threshold']:.0%} |"
        if summary["refusal"] is not None else "",
        f"| Hesap sorularında calculate kullanımı | {summary['calculate_used']} | (bilgi) |",
        f"| Ortalama cevap süresi | {summary['avg_seconds']} sn | (bilgi) |", "",
        f"**Sonuç: {'doğrulanmış rozeti verilebilir' if summary['verified'] else 'doğrulanmış DEĞİL'}**"
        + ("" if full else " (kısmi koşu — rozet yalnızca tam setle)"), "",
        "## Tür kırılımı", "", "| Tür | Geçen |", "|---|---|",
        *[f"| {k} | {sum(r['passed'] for r in v)}/{len(v)} |" for k, v in by_kind.items()], "",
        "## Kalanlar", "",
    ]
    failed = [r for r in results if not r["passed"]]
    lines += [f"- **{r['id']}** {r['q']} — {'; '.join(r['notes'])}\n  > {r['answer'][:300].replace(chr(10), ' ')}"
              for r in failed] or ["Yok."]
    return "\n".join(line for line in lines if line is not None) + "\n", summary


def rescore(template: str, spec: dict, path: Path) -> int:
    """Puanlayıcı düzeltildiğinde: kayıtlı cevaplar yeniden puanlanır. Kaynak/adım bilgisi olmayan eski
    kayıtlarda atıf ve hesap sütunları eski değerini korur (yalnızca metin ölçütleri yeniden hesaplanır)."""
    old = json.loads(path.read_text(encoding="utf-8"))
    by_id = {s["id"]: s for s in spec["scenarios"]}
    results = []
    for r in old["results"]:
        sc = score(by_id[r["id"]], r["answer"], r.get("sources", []), r.get("steps", []))
        cite_ok = sc.cite_ok if "sources" in r else r["cite_ok"]
        passed = sc.facts_ok and cite_ok is not False and sc.refused is not False
        results.append({**r, "passed": passed, "cite_ok": cite_ok, "notes": sc.notes,
                        "used_calculate": sc.used_calculate if "steps" in r else r["used_calculate"]})
    elapsed = sum(r["seconds"] for r in results)
    report, summary = _report(template, results, spec, old["summary"].get("chunks", 42), elapsed)
    summary["date"] = old["summary"]["date"]
    report = report.replace("# Değerlendirme:", "# Değerlendirme (yeniden puanlandı):", 1)
    path.with_suffix(".md").write_text(report, encoding="utf-8")
    path.write_text(json.dumps({"summary": summary, "results": results, "rescored_from": old["summary"]},
                               ensure_ascii=False, indent=1), encoding="utf-8")
    print(report)
    return 0


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("template")
    ap.add_argument("-n", type=int, default=0, help="yalnızca ilk n senaryo")
    ap.add_argument("--rescore", type=Path, help="kayıtlı sonuç JSON'unu modeli çağırmadan yeniden puanla")
    args = ap.parse_args()
    spec = yaml.safe_load((HERE / f"{args.template}.yaml").read_text(encoding="utf-8"))
    if args.rescore:
        return rescore(args.template, spec, args.rescore)
    scenarios = spec["scenarios"][: args.n or None]
    core, rag = EvalSettings(), RagSettings()
    if not core.litellm_master_key or not rag.system_ingest_key:
        print("LITELLM_MASTER_KEY ve SYSTEM_INGEST_KEY gerekli (infra/.env)", file=sys.stderr)
        return 2
    defaults = load_defaults(core.limits_file)
    models = catalog(core.models_file, core.model_backend)
    template = load_catalog(CATALOG, defaults[Limit.TOOLS_PER_ASSISTANT])[args.template]
    assistant = AssistantDefinition.from_definition(template.slug, template.name, template.definition)

    passwords = harness.new_passwords()
    started = time.perf_counter()
    with harness.container(passwords) as pg:
        harness.migrate(pg, passwords)
        async with httpx.AsyncClient(base_url=core.litellm_base_url, timeout=300) as http:
            tenant, collection, chunks = await harness.ingest(harness.url(pg, "owner", passwords), http,
                                                              rag.system_ingest_key, rag.embedding_dimensions)
            key, token = await _temp_key(http, core.litellm_master_key,
                                         [models.name(r) for r in ("strong", "medium", "embedding")])
            engine = make_engine(harness.url(pg, "app", passwords))
            sessions = async_sessionmaker(engine, expire_on_commit=False)
            runner = AgentRunner(LiteLLMGateway(http), FixedLimits(defaults), InProcessSearch(sessions, http, rag),
                                 PgLibrary(sessions), ConcurrencyGate(), store=None,  # type: ignore[arg-type]
                                 model_name=models.name)
            caller = CallerKey(key=key, tenant_id=tenant, alias="eval")
            results = []
            try:
                for i, s in enumerate(scenarios, 1):
                    t0 = time.perf_counter()
                    try:
                        res = await runner.run(caller, assistant, [{"role": "user", "content": s["q"]}],
                                               (collection,), None)
                        answer = res.answer
                        sources = [{"n": x.n, "heading_path": list(x.heading_path)} for x in res.sources]
                        steps = [{"tool": x.tool, "ok": x.ok} for x in res.steps]
                    except Exception as exc:                      # bir senaryo düşerse set sürer
                        log.warning("eval.case_failed", exc_info=True)
                        answer, sources, steps = f"HATA: {type(exc).__name__}", [], []
                    sc = score(s, answer, sources, steps)
                    secs = time.perf_counter() - t0
                    results.append({"id": s["id"], "kind": s["kind"], "q": s["q"], "answer": answer,
                                    "sources": sources, "steps": steps,
                                    "passed": sc.passed, "cite_ok": sc.cite_ok, "used_calculate": sc.used_calculate,
                                    "notes": sc.notes, "seconds": round(secs, 1)})
                    print(f"[{i:2}/{len(scenarios)}] {s['id']} {'GEÇTİ' if sc.passed else 'KALDI'} "
                          f"({secs:.0f} sn) {'; '.join(sc.notes)}", flush=True)
            finally:
                await http.post("/key/delete", headers={"Authorization": f"Bearer {core.litellm_master_key}"},
                                json={"keys": [token]})
                await engine.dispose()
    report, summary = _report(args.template, results, spec, chunks, time.perf_counter() - started)
    REPORTS.mkdir(exist_ok=True)
    partial = "" if len(scenarios) == len(spec["scenarios"]) else f"-ilk{len(scenarios)}"
    stem = f"{summary['date']}-{args.template}{partial}"
    (REPORTS / f"{stem}.md").write_text(report, encoding="utf-8")
    (REPORTS / f"{stem}.json").write_text(json.dumps({"summary": summary, "results": results}, ensure_ascii=False,
                                                     indent=1), encoding="utf-8")
    print("\n" + report)
    print(f"Rapor: evals/reports/{stem}.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
