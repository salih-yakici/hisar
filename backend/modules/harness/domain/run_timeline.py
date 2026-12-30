"""Koşu izinin zaman çizelgesi (ADR-031, ADR-050; KAY): içeriksiz olaylar ve sayının tavanı. Girdi, çıktı, dosya adı ve
kişi yazılmaz; okuyan salt okunur rol de var."""
from __future__ import annotations

from collections.abc import Sequence
from pathlib import PurePosixPath
from typing import Any

from modules.harness.domain.agent import Step

TIMELINE_MAX = 200                                   # `runs.timeline` CHECK'i (göç 0055); iç adımlar da sayılır
KEPT = frozenset({"approval", "limit"})              # tavan aşılınca düşmeyen olaylar (son olay da düşmez)
_FILE_TYPE_CHARS = 8


def tool_event(step: Step) -> dict[str, Any]:
    """Araç adımı → olay; iç adımlar aynı alanlarla."""
    language = {"language": "bash" if step.arguments.get("language") == "bash" else "python"} \
        if step.tool == "run_code" else {}
    return {"k": "tool", **_step(step), **language}


def _step(step: Step) -> dict[str, Any]:
    return {**({"id": step.call_id} if step.call_id else {}), "tool": step.recorded_name[:120], "ok": step.ok,
            **({"ms": step.ms} if step.ms is not None else {}), **({"error": step.error} if step.error else {}),
            **({"count": step.count} if step.count is not None else {}), **({"pending": True} if step.pending else {}),
            **({"steps": [_step(c) for c in step.children]} if step.children else {})}


def add_files(event: dict[str, Any], files: Sequence[Any]) -> None:
    """Üretilen dosyalar olaya sayı, tür ve toplam boyutla; adın kendisi değil. Tür yalnız tanınan uzantıdan: uzantı
    yerine yazılmış serbest metin geçmez."""
    types = {kind for f in files if f.content_type != "application/octet-stream"
             and (kind := PurePosixPath(f.name).suffix[1:].lower()).isascii() and kind.isalnum()
             and len(kind) <= _FILE_TYPE_CHARS}
    event["file_count"] = event.get("file_count", 0) + len(files)
    event["file_types"] = sorted(types | set(event.get("file_types", ())))
    event["file_bytes"] = event.get("file_bytes", 0) + sum(f.size for f in files)


def add_code_files(events: Sequence[dict[str, Any]], files: Sequence[Any]) -> str | None:
    """Kodun dosyaları koşu kapanırken teslim edilir: son kod çalıştıran olaya (alt görevde koştuysa onunkine).
    Dönen: o olayın çağrı kimliği."""
    ran = next((e for e in reversed(events) if e["k"] == "tool" and _ran_code(e)), None)
    if not files or ran is None:
        return None
    add_files(ran, files)
    return ran.get("id")


def _ran_code(event: dict[str, Any]) -> bool:
    return event["tool"] == "run_code" or any(_ran_code(s) for s in event.get("steps", ()))


def fit_timeline(events: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Tavana sığan çizelge: önce onay ve sınır olayları, sonra son olay, kalan yere baştan ötekiler; düşenlerin sayısı
    (iç adımlar dahil) son olayda `dropped`."""
    total = sum(map(_size, events))
    if total <= TIMELINE_MAX:
        return list(events)
    last, kept, room = len(events) - 1, dict[int, dict[str, Any]](), TIMELINE_MAX
    first = [i for i in range(last) if events[i]["k"] in KEPT][:TIMELINE_MAX - 1]     # son olaya hep yer kalır
    for i in dict.fromkeys((*first, last, *range(last))):
        if room and i not in kept:
            kept[i] = _trimmed(events[i], room - (i in first))
            room -= _size(kept[i])
    out = [kept[i] for i in sorted(kept)]
    return [*out[:-1], {**out[-1], "dropped": total - (TIMELINE_MAX - room)}]


def _size(event: dict[str, Any]) -> int:
    return 1 + sum(_size(s) for s in event.get("steps", ()))


def _trimmed(event: dict[str, Any], room: int) -> dict[str, Any]:
    """Olay, `room`'a sığan iç adımlarıyla."""
    steps, left = list[dict[str, Any]](), room - 1
    for inner in event.get("steps", ()):
        if left:
            steps.append(_trimmed(inner, left))
            left -= _size(steps[-1])
    return {**{k: v for k, v in event.items() if k != "steps"}, **({"steps": steps} if steps else {})}
