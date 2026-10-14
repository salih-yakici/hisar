"""Ölçüm koşusu Langfuse veri seti / deneyi olarak (H19, ADR-058). İç koda import yok (ürün katmanı da kullanır).

Set YAML / JSON olarak git'te kalır; her koşuda Langfuse veri setine eşitlenir (öğe kimliği sabit: senaryo kimliği)
ve Langfuse'un kendi deney mekanizmasıyla (`run_experiment`) koşar: her öğe izlenir, değerlendiriciler puan yazar,
koşu veri setine bağlanır. Langfuse ayarlı değilse (ya da ulaşılamıyorsa) aynı görev ve değerlendiriciler yerelde
koşar; özet her iki durumda `evals/reports/*.md`. Yalnızca evals'in kendi sentetik setleri yazılır; kurum verisi
Langfuse'a gitmez (ANAYASA §7.7).
"""
from __future__ import annotations

import asyncio
import logging
import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ENV_FILE = Path(__file__).resolve().parents[1] / "infra" / ".env"
log = logging.getLogger("hisar.evals")

Task = Callable[[dict], Awaitable[Any]]                       # öğe → çıktı
Evaluator = Callable[[dict, Any], list[dict]]                 # (öğe, çıktı) → [{name, value, comment?}]


def env(name: str, default: str | None = None) -> str | None:
    """Ortam değişkeni, yoksa infra/.env (sır ekrana yazılmaz)."""
    if os.environ.get(name):
        return os.environ[name]
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() == name:
                return value.split(" #", 1)[0].strip() or default
    return default


def run_name(label: str) -> str:
    """Koşunun Langfuse'taki adı: aynı gün ikinci koşu ayrı koşu olur (dakika damgası)."""
    from datetime import datetime
    return f"{datetime.now().strftime('%Y-%m-%dT%H%M')}-{label}"


@dataclass
class Result:
    item: dict
    output: Any
    scores: dict[str, Any]


def _langfuse():
    public, secret = env("LANGFUSE_PUBLIC_KEY"), env("LANGFUSE_SECRET_KEY")
    if not (public and secret) or env("EVAL_LANGFUSE", "1") == "0":
        return None
    from langfuse import Langfuse
    client = Langfuse(public_key=public, secret_key=secret, host=env("LANGFUSE_EVAL_HOST", "http://localhost:3000"))
    try:
        if client.auth_check():
            return client
    except Exception:  # noqa: BLE001 — Langfuse kapalıysa koşu yerelde sürer
        log.warning("eval.langfuse_unreachable", exc_info=True)     # make up-obs? koşu yerelde, yalnızca .md özet
    return None


def _sync_dataset(lf, dataset: str, description: str, items: list[dict]):
    from langfuse.api.commons.errors.not_found_error import NotFoundError
    try:
        lf.get_dataset(dataset)
    except NotFoundError:                                     # yoksa açılır
        lf.create_dataset(name=dataset, description=description)
    for it in items:                                          # aynı kimlik: güncellenir (upsert)
        lf.create_dataset_item(dataset_name=dataset, id=f"{dataset}/{it['id']}", input=it["input"],
                               expected_output=it.get("expected_output"), metadata={"id": it["id"],
                                                                                    **it.get("metadata", {})})
    wanted = {f"{dataset}/{it['id']}" for it in items}
    return [d for d in lf.get_dataset(dataset).items if d.id in wanted]


async def run(dataset: str, description: str, run_name: str, items: list[dict], task: Task,
              evaluators: list[Evaluator], on_done: Callable[[Result], None] | None = None,
              ) -> tuple[list[Result], str | None]:
    """`items`: [{id, input, expected_output?, metadata?}] → (sonuçlar `items` sırasıyla, Langfuse koşusunun adresi ya
    da None). Görev sırayla koşar (yerel model); görev kendi HTTP istemcisini açar (Langfuse deneyi ayrı bir olay
    döngüsünde koşabilir)."""
    lf = _langfuse()
    if lf is None:
        out = []
        for it in items:
            output = await task(it)
            res = Result(it, output, {e["name"]: e["value"] for ev in evaluators for e in ev(it, output)})
            out.append(res)
            if on_done:
                on_done(res)
        return out, None
    by_id = {f"{dataset}/{it['id']}": it for it in items}

    async def lf_task(*, item, **_):
        return await task(by_id[item.id])

    def lf_evaluator(ev: Evaluator):
        def wrapped(*, input, output, expected_output=None, metadata=None, **_):    # noqa: A002 — Langfuse imzası
            it = by_id[f"{dataset}/{metadata['id']}"]
            found = ev(it, output)
            if on_done:
                on_done(Result(it, output, {e["name"]: e["value"] for e in found}))
            return found
        return wrapped

    data = _sync_dataset(lf, dataset, description, items)
    result = await asyncio.to_thread(lf.run_experiment, name=dataset, run_name=run_name, description=description,
                                     data=data, task=lf_task, evaluators=[lf_evaluator(e) for e in evaluators],
                                     max_concurrency=1)
    lf.flush()
    found = {r.item.id: r for r in result.item_results}
    return [Result(by_id[k], found[k].output, {e.name: e.value for e in found[k].evaluations})
            for k in by_id if k in found], result.dataset_run_url or run_name
