"""Araç adımının koşu birikimleri, araç iletisinin `artifact`'ında (H20 adım 7b, LangChain `ToolMessage.artifact`).

Adımlar, atıf kaynakları ve iz satırları koşu boyunca bellekte birikir (`AgentResult`, `Toolbox`). Her araç sonucu
kendi payını iletiyle taşır: ileti grafiğin durumuyla checkpoint'e girer, düşen arka plan koşusu kurtarılınca
birikimler buradan yeniden kurulur. `artifact` modele gitmez (yalnızca `content`); veri checkpoint'te zaten olan
araç sonucundan fazlası değildir.
"""
from __future__ import annotations

from dataclasses import asdict, fields
from typing import Any
from uuid import UUID

from agent_service.domain.agent import Source, Step

KEY = "hisar"
RUN_KEY = "hisar_run"         # pay hangi koşunun (thread'de önceki koşuların payı kurtarmaya karışmaz); checkpoint
                              # meta verisinde de aynı ad
THREAD_KEY = "hisar_thread"   # checkpoint meta verisi: Agent Protocol thread'i (saklama süpürmez; silme olayla)
_STEP_FIELDS = frozenset(f.name for f in fields(Step))


def pack(steps: list[Step], sources: list[Source], trace: list[dict], run: str | None = None) -> dict:
    return {KEY: {RUN_KEY: run, "steps": [_step_out(s) for s in steps],
                  "sources": [{**asdict(s), "document_id": str(s.document_id), "heading_path": list(s.heading_path)}
                              for s in sources],
                  "trace": [dict(t) for t in trace]}}


def unpack(artifact: Any, run: str | None = None) -> tuple[list[Step], list[Source], list[dict]]:
    """Hisar'ın yazmadığı, başka koşunun (`run` verildiyse) ya da bozuk artifact boş döner (koşu yine sürer,
    yalnızca o payı eksik kalır)."""
    data = artifact.get(KEY) if isinstance(artifact, dict) else None
    if not isinstance(data, dict) or (run is not None and data.get(RUN_KEY) != run):
        return [], [], []
    try:
        steps = [_step_in(s) for s in data.get("steps") or []]
        sources = [Source(int(s["n"]), UUID(s["document_id"]), str(s["filename"]), tuple(s["heading_path"]),
                          s.get("page_from")) for s in data.get("sources") or []]
    except (KeyError, TypeError, ValueError):
        return [], [], []
    return steps, sources, [t for t in data.get("trace") or [] if isinstance(t, dict)]


def step_event(step: Step) -> dict:
    """Adım → akıştaki adım olayı (canlı akıştakiyle aynı alanlar; boş olanlar yok)."""
    out: dict = {"type": "step", "tool": step.tool, "ok": step.ok, "arguments": step.arguments}
    for name in ("error", "message", "count", "output"):
        if getattr(step, name) is not None:
            out[name] = getattr(step, name)
    for name in ("pending", "dry_run", "empty"):
        if getattr(step, name):
            out[name] = True
    return out


def _step_out(step: Step) -> dict:
    return {**{f: getattr(step, f) for f in _STEP_FIELDS if f != "children"},
            "children": [_step_out(c) for c in step.children]}


def _step_in(data: dict) -> Step:
    known = {k: v for k, v in data.items() if k in _STEP_FIELDS and k != "children"}
    return Step(**known, children=tuple(_step_in(c) for c in data.get("children") or []))
