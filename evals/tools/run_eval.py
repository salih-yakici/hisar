"""Araç seçimi ölçümü (ADR-048): sentetik katalogda (12 sistem, ~100 araç) soruya en yakın araçlar arasında doğru
araç var mı. Sıralama ajanınkiyle aynı: araç metni `bağlantı · başlık: açıklama` (ingest-worker tool_text) ve soru
bge-m3 ile gömülür, kosinüs benzerliği (pgvector `<=>` ile aynı ölçü). Önkoşul: `make up` (LiteLLM + bge-m3) ve
infra/.env içinde SYSTEM_INGEST_KEY. Sonuç evals/reports/<tarih>-araç-seçimi.md.
"""
from __future__ import annotations

import asyncio
import json
import math
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import httpx  # noqa: E402

import harness  # noqa: E402
from hisar_core.embeddings import embed  # noqa: E402
from ingest_worker.workflows.connections.tool_catalog import tool_text  # noqa: E402
from rag_service.config import RagSettings  # noqa: E402

KS = (1, 3, 8)
THRESHOLD = 0.30           # tool_select_min_score varsayılanı (yüzde 30)


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


async def main() -> int:
    settings = RagSettings()
    if not settings.system_ingest_key:
        print("SYSTEM_INGEST_KEY tanımlı değil: cd infra && make ingest-key", file=sys.stderr)
        return 2
    catalog = json.loads((HERE / "catalog.json").read_text())["systems"]
    contexts = json.loads((HERE / "catalog.json").read_text()).get("contexts", {})
    tools = [(system, name, tool_text(system, name, desc, contexts.get(system)))
             for system, items in catalog.items() for name, desc in items]
    questions = json.loads((HERE / "questions.json").read_text())["questions"]
    model, meta = harness.embedding_model(), {"purpose": "eval_tools"}
    async with httpx.AsyncClient(base_url=settings.litellm_base_url, timeout=120) as http:
        vectors: list[list[float]] = []
        for i in range(0, len(tools), 32):
            vectors += await embed(http, settings.system_ingest_key, [t for _, _, t in tools[i:i + 32]], meta,
                                   settings.embedding_dimensions, model=model)
        qv = await embed(http, settings.system_ingest_key, [q["q"] for q in questions], meta,
                         settings.embedding_dimensions, model=model)
    hits = {k: 0 for k in KS}
    rr, above, misses = 0.0, 0, []
    for q, v in zip(questions, qv, strict=True):
        ranked = sorted(((cosine(v, tv), name) for (_, name, _), tv in zip(tools, vectors, strict=True)), reverse=True)
        names = [n for _, n in ranked]
        rank = names.index(q["tool"]) + 1
        score = next(s for s, n in ranked if n == q["tool"])
        rr += 1 / rank
        above += score >= THRESHOLD
        for k in KS:
            hits[k] += rank <= k
        if rank > 8:
            misses.append(f"- “{q['q']}” → beklenen `{q['tool']}` {rank}. sırada (benzerlik {score:.2f}); "
                          f"ilk: `{names[0]}`")
    n = len(questions)
    lines = [f"# Araç seçimi ölçümü — {date.today().isoformat()}", "",
             f"Katalog: {len(catalog)} sistem, {len(tools)} araç · {n} soru · gömme `{model}` (kosinüs).", "",
             "| Ölçü | Değer |", "|---|---|",
             *[f"| Recall@{k} | {hits[k] / n:.2f} ({hits[k]}/{n}) |" for k in KS],
             f"| MRR | {rr / n:.2f} |",
             f"| Doğru aracın benzerliği ≥ {THRESHOLD:.2f} (eşik) | {above / n:.2f} |", ""]
    lines += ["## İlk 8'de olmayanlar (`arac_ara` ile bulunması gerekenler)", "", *(misses or ["- yok"]), ""]
    report = "\n".join(lines)
    print(report)
    out = HERE.parent / "reports" / f"{date.today().isoformat()}-arac-secimi.md"
    out.write_text(report, encoding="utf-8")
    print(f"\nRapor: {out.relative_to(HERE.parent.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
