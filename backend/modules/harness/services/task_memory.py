"""Görev belleği (OT O4, ADR-076; K3): LangGraph'ın uzun süreli belleği (`BaseStore`, Postgres; göç 0068) üzerinde iki
araç — `hatirla` (yaz) ve `hatirlananlar` (oku). Ad alanı görevin kendisi (`task`, <görev>): koşular arası "dün neyi
yaptım". Yalnızca kademe 3–4 görevde ve asistanda "görev belleği" açıksa; kayıt sayısı kurumun `task_memory_items`
kısıtıyla. İçerik loglanmaz; adımda yalnızca anahtar."""
from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from modules.harness.domain.agent import Step

log = logging.getLogger("hisar.agent")
REMEMBER, RECALL = "hatirla", "hatirlananlar"
KEY_MAX, NOTE_MAX, RECALL_MAX = 80, 500, 50

REMEMBER_SCHEMA = {"type": "function", "function": {
    "name": REMEMBER,
    "description": ("Bu görevin sonraki çalışmalarında hatırlaman gereken kısa bir notu kaydet (ör. işlediğin kayıt, "
                    "verdiğin karar). Aynı anahtar yeniden yazılırsa not güncellenir."),
    "parameters": {"type": "object", "properties": {
        "anahtar": {"type": "string", "description": "Kısa, tekil anahtar (ör. kart numarası)"},
        "not": {"type": "string", "description": "Hatırlanacak not (en çok 500 karakter)"}},
        "required": ["anahtar", "not"]}}}
RECALL_SCHEMA = {"type": "function", "function": {
    "name": RECALL,
    "description": "Bu görevin önceki çalışmalarında kaydettiğin notları listeler. İşe başlamadan önce çağır.",
    "parameters": {"type": "object", "properties": {}}}}


def namespace(task_id: str) -> tuple[str, str]:
    return ("task", task_id)


@dataclass
class MemoryTools:
    store: Any                                   # langgraph BaseStore (kiracı havuzu, RLS)
    task_id: str
    limit: int
    add_step: Callable[[Step], Awaitable[None]]

    async def remember(self, args: dict) -> str:
        key = " ".join(str(args.get("anahtar", "")).split())[:KEY_MAX]
        note = str(args.get("not", "")).strip()[:NOTE_MAX]
        if not key or not note:
            return "Araç başarısız: anahtar ve not gerekli."
        ns = namespace(self.task_id)
        if await self.store.aget(ns, key) is None and len(await self.store.asearch(ns, limit=self.limit)) >= self.limit:
            await self.add_step(Step(REMEMBER, {"anahtar": key}, False, "failed"))
            return f"Araç başarısız: görev belleği dolu (en çok {self.limit} not). Eski notları kullanmaya devam et."
        await self.store.aput(ns, key, {"not": note})
        await self.add_step(Step(REMEMBER, {"anahtar": key}, True, None))
        log.info("agent.tool", extra={"tool": REMEMBER, "ok": True})
        return f"Kaydedildi: {key}"

    async def recall(self, args: dict) -> str:
        items = await self.store.asearch(namespace(self.task_id), limit=RECALL_MAX)
        await self.add_step(Step(RECALL, {}, True, None, count=len(items), empty=not items))
        log.info("agent.tool", extra={"tool": RECALL, "ok": True, "count": len(items)})
        if not items:
            return "Bu görev için kayıtlı not yok."
        return "\n".join(f"- {i.key}: {(i.value or {}).get('not', '')}" for i in items)
