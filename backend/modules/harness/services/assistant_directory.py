"""Agent Protocol asistan uçları (AP adım 1): arama, sayım, okuma, şemalar. Kaynak `AgentSources` (HS 4b).

Yanıt `langgraph_sdk.schema.Assistant` biçimi; tanım hiçbir alana girmez (mühürlü ajan dahil). Yazma uçları yok:
asistan studio'da yönetilir (yayın, dört göz, değerlendirme). Gömme anahtarı yalnızca kendi asistanını görür.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from hisar_core.errors import AppError
from hisar_core.json_values import is_array, is_object
from hisar_core.limits import Limit
from modules.harness.contract import AGENT_SORTS, AgentInfo, ConfigSchema, fold_name
from modules.harness.domain.caller import CallerKey
from modules.harness.ports import TenantLimits
from modules.harness.services.agent_sources import AgentSources

ASSISTANT_FIELDS = ("assistant_id", "graph_id", "config", "context", "metadata", "version", "name", "description",
                    "created_at", "updated_at")
_SEARCH_KEYS = {"metadata", "graph_id", "name", "limit", "offset", "sort_by", "sort_order", "select"}

_MESSAGES = {"type": "array", "items": {"type": "object", "required": ["role", "content"], "properties": {
    "role": {"enum": ["user", "assistant"]}, "content": {"type": "string"}}}}
INPUT_SCHEMA = {"type": "object", "required": ["messages"], "properties": {"messages": _MESSAGES}}
OUTPUT_SCHEMA = {"type": "object", "properties": {
    "messages": {"type": "array", "items": {"type": "object", "properties": {
        "type": {"const": "ai"}, "content": {"type": "string"}}}},
    "hisar": {"type": "object", "description": "kaynaklar, adımlar, onay, dosyalar"},
    "usage": {"type": ["object", "null"]}}}


def assistant_out(info: AgentInfo) -> dict[str, Any]:
    return {"assistant_id": info.assistant_id, "graph_id": info.assistant_id.partition(":")[0], "config": {},
            "context": {}, "metadata": {}, "version": info.version, "name": info.name,
            "description": info.description, "created_at": info.created_at.isoformat(),
            "updated_at": info.updated_at.isoformat()}


class AssistantDirectory:
    def __init__(self, sources: AgentSources, limits: TenantLimits,
                 context_schema: Callable[[ConfigSchema], dict[str, Any]]) -> None:
        """`context_schema`: yapılandırma şeması → JSON Schema (harness'in doğrulayıcısıyla aynı model)."""
        self._sources, self._limits, self._context_schema = sources, limits, context_schema

    async def search(self, caller: CallerKey, payload: object) -> list[dict[str, Any]]:
        q = await self._query(caller, payload)
        if q["none"]:
            return []
        if caller.is_embed:
            infos = [i for i in [await self._own(caller)] if i is not None and _matches(i, q)]
            infos = infos[q["offset"]:q["offset"] + q["limit"]]
        else:
            infos = await self._sources.search(caller.tenant_id, name=q["name"], graph_id=q["graph_id"],
                                               sort=q["sort"], descending=q["descending"], limit=q["limit"],
                                               offset=q["offset"])
        select = q["select"]
        return [{k: v for k, v in assistant_out(i).items() if select is None or k in select} for i in infos]

    async def count(self, caller: CallerKey, payload: object) -> int:
        q = await self._query(caller, payload, paging=False)
        if q["none"]:
            return 0
        if caller.is_embed:
            own = await self._own(caller)
            return int(own is not None and _matches(own, q))
        return await self._sources.count(caller.tenant_id, name=q["name"], graph_id=q["graph_id"])

    async def get(self, caller: CallerKey, assistant_id: str) -> dict[str, Any]:
        return assistant_out(await self._info(caller, assistant_id))

    async def schemas(self, caller: CallerKey, assistant_id: str) -> dict[str, Any]:
        info = await self._info(caller, assistant_id)
        return {"graph_id": info.assistant_id.partition(":")[0], "input_schema": INPUT_SCHEMA,
                "output_schema": OUTPUT_SCHEMA, "state_schema": OUTPUT_SCHEMA, "config_schema": None,
                "context_schema": self._context_schema(info.config_schema)}

    async def _info(self, caller: CallerKey, assistant_id: str) -> AgentInfo:
        if caller.is_embed and assistant_id != f"assistant:{caller.embed_assistant}":
            info = None
        else:
            info = await self._sources.describe(caller.tenant_id, assistant_id)
        if info is None:
            raise AppError("assistant_not_found", 404, "Asistan bulunamadı")
        return info

    async def _own(self, caller: CallerKey) -> AgentInfo | None:
        return await self._sources.describe(caller.tenant_id, f"assistant:{caller.embed_assistant}")

    async def _query(self, caller: CallerKey, payload: object, *, paging: bool = True) -> dict[str, Any]:
        """Agent Protocol arama gövdesi. `metadata` süzgeci: asistanlarda metadata yok → boş liste."""
        body: dict[str, Any] = payload if is_object(payload) else {}       # istek gövdesi: alanlar aşağıda denetlenir
        if not is_object(payload) or set(body) - _SEARCH_KEYS:
            raise AppError("validation_error", 422, "Arama gövdesi geçersiz")
        page_max = await self._limits.get(caller.tenant_id, Limit.AGENT_PROTOCOL_PAGE_MAX)
        limit, offset = body.get("limit", 10), body.get("offset", 0)
        if paging and not (_int(limit) and 1 <= limit <= page_max and _int(offset) and offset >= 0):
            raise AppError("validation_error", 422, f"limit 1–{page_max}, offset ≥ 0 olmalı")
        sort, order = body.get("sort_by") or "name", body.get("sort_order") or "asc"
        if sort not in AGENT_SORTS or order not in ("asc", "desc"):
            raise AppError("validation_error", 422, f"sort_by: {', '.join(AGENT_SORTS)}; sort_order: asc | desc")
        select = body.get("select")
        if select is not None and (not is_array(select) or set(select) - set(ASSISTANT_FIELDS)):
            raise AppError("validation_error", 422, "select: bilinmeyen alan")
        name, graph_id = body.get("name"), body.get("graph_id")
        if not (name is None or isinstance(name, str)) or not (graph_id is None or isinstance(graph_id, str)):
            raise AppError("validation_error", 422, "name / graph_id metin olmalı")
        metadata = body.get("metadata")
        return {"name": name or None, "graph_id": graph_id, "sort": sort, "descending": order == "desc",
                "limit": limit, "offset": offset, "select": select, "none": bool(metadata)}


def _int(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _matches(info: AgentInfo, q: dict[str, Any]) -> bool:
    return (q["name"] is None or fold_name(q["name"]) in fold_name(info.name)) and \
        (q["graph_id"] is None or info.assistant_id.partition(":")[0] == q["graph_id"])
