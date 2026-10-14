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
_STEP_FIELDS = frozenset(f.name for f in fields(Step))


def pack(steps: list[Step], sources: list[Source], trace: list[dict]) -> dict:
    return {KEY: {"steps": [_step_out(s) for s in steps],
                  "sources": [{**asdict(s), "document_id": str(s.document_id), "heading_path": list(s.heading_path)}
                              for s in sources],
                  "trace": [dict(t) for t in trace]}}


def unpack(artifact: Any) -> tuple[list[Step], list[Source], list[dict]]:
    """Hisar'ın yazmadığı ya da bozuk artifact boş döner (koşu yine sürer, yalnızca o payı eksik kalır)."""
    data = artifact.get(KEY) if isinstance(artifact, dict) else None
    if not isinstance(data, dict):
        return [], [], []
    try:
        steps = [_step_in(s) for s in data.get("steps") or []]
        sources = [Source(int(s["n"]), UUID(s["document_id"]), str(s["filename"]), tuple(s["heading_path"]),
                          s.get("page_from")) for s in data.get("sources") or []]
    except (KeyError, TypeError, ValueError):
        return [], [], []
    return steps, sources, [t for t in data.get("trace") or [] if isinstance(t, dict)]


def _step_out(step: Step) -> dict:
    return {**{f: getattr(step, f) for f in _STEP_FIELDS if f != "children"},
            "children": [_step_out(c) for c in step.children]}


def _step_in(data: dict) -> Step:
    known = {k: v for k, v in data.items() if k in _STEP_FIELDS and k != "children"}
    return Step(**known, children=tuple(_step_in(c) for c in data.get("children") or []))
