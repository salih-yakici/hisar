"""Araç adımının koşu birikimleri, araç iletisinin `artifact`'ında (H20 adım 7b, LangChain `ToolMessage.artifact`).

Adımlar, atıf kaynakları ve iz satırları koşu boyunca bellekte birikir (`AgentResult`, `Toolbox`). Her araç sonucu
kendi payını iletiyle taşır: ileti grafiğin durumuyla checkpoint'e girer, düşen arka plan koşusu kurtarılınca
birikimler buradan yeniden kurulur. `artifact` modele gitmez (yalnızca `content`); veri checkpoint'te zaten olan
araç sonucundan fazlası değildir.
"""
from __future__ import annotations

from dataclasses import asdict, fields, replace
from typing import Any
from uuid import UUID

from hisar_core.json_values import is_object
from modules.harness.domain.agent import Source, Step

KEY = "hisar"
RUN_KEY = "hisar_run"         # pay hangi koşunun (thread'de önceki koşuların payı kurtarmaya karışmaz); checkpoint
                              # meta verisinde de aynı ad
THREAD_KEY = "hisar_thread"   # checkpoint meta verisi: Agent Protocol thread'i (saklama süpürmez; silme olayla)
SEALED_KEY = "hisar_sealed"   # checkpoint meta verisi: thread'de mühürlü ajan koştu; durum dışarı içeriksiz (MP D3)
_STEP_FIELDS = frozenset(f.name for f in fields(Step))


def pack(steps: list[Step], sources: list[Source], trace: list[dict[str, Any]],
         run: str | None = None) -> dict[str, Any]:
    return {KEY: {RUN_KEY: run, "steps": [_step_out(s) for s in steps],
                  "sources": [{**asdict(s), "document_id": str(s.document_id), "heading_path": list(s.heading_path)}
                              for s in sources],
                  "trace": [dict(t) for t in trace]}}


def unpack(artifact: Any, run: str | None = None) -> tuple[list[Step], list[Source], list[dict[str, Any]]]:
    """Hisar'ın yazmadığı, başka koşunun (`run` verildiyse) ya da bozuk artifact boş döner (koşu yine sürer,
    yalnızca o payı eksik kalır)."""
    found = artifact.get(KEY) if is_object(artifact) else None
    if not is_object(found) or (run is not None and found.get(RUN_KEY) != run):
        return [], [], []
    data: dict[str, Any] = found        # kayıtlı iz dış veri: bozuk alan aşağıda istisnayla boş döner
    try:
        steps = [_step_in(s) for s in data.get("steps") or ()]
        sources = [Source(int(s["n"]), UUID(s["document_id"]), str(s["filename"]), tuple(s["heading_path"]),
                          s.get("page_from")) for s in data.get("sources") or ()]
    except (KeyError, TypeError, ValueError):
        return [], [], []
    return steps, sources, [t for t in data.get("trace") or () if is_object(t)]


def seal_step(step: Step, *, sealed: bool, hide_tools: bool = False) -> Step:
    """Mühürlü ajanın adımı (MP adım 4b): argüman, bağlı sistem iletisi ve kod çıktısı yok (yalnızca kodun dili);
    skill adı paketin içeriğidir; paket işaretlerse (MK4) bağlı sistem aracının adı da yok. Mühürsüzde aynısı."""
    if not sealed:
        return step
    tool = "skill" if step.tool.startswith("skill:") else "mcp" if hide_tools and step.tool.startswith("mcp:") \
        else step.tool
    shown = {"language": step.arguments["language"]} if step.tool == "run_code" and "language" in step.arguments else {}
    return replace(step, tool=tool, arguments=shown, message=None, output=None, catalog=None, title=None,
                   found_titles=None)


def step_event(step: Step) -> dict[str, Any]:
    """Adım → akıştaki adım olayı (canlı akıştakiyle aynı alanlar; boş olanlar yok)."""
    out: dict[str, Any] = {"type": "step", "tool": step.tool, "ok": step.ok, "arguments": step.arguments}
    for name in ("error", "message", "count", "output", "link", "duration_ms", "catalog", "title"):
        if getattr(step, name) is not None:
            out[name] = getattr(step, name)
    if step.found_titles:
        out["found_titles"] = list(step.found_titles)
    for name in ("pending", "dry_run", "empty", "auto"):
        if getattr(step, name):
            out[name] = True
    return out


def _step_out(step: Step) -> dict[str, Any]:
    return {**{f: getattr(step, f) for f in _STEP_FIELDS if f != "children"},
            "found_titles": list(step.found_titles) if step.found_titles else None,
            "children": [_step_out(c) for c in step.children]}


def _step_in(data: dict[str, Any]) -> Step:
    known = {k: v for k, v in data.items() if k in _STEP_FIELDS and k not in ("children", "found_titles")}
    return Step(**known, found_titles=tuple(data.get("found_titles") or ()) or None,
                children=tuple(_step_in(c) for c in data.get("children") or ()))
