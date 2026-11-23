"""Ajan yapılandırma değerleri (HS adım 4b): şemadan Pydantic modeli kurulur; değerler onunla doğrulanır, panel ve
Agent Protocol için JSON Schema da ondan üretilir (LangGraph `context_schema` yaklaşımı, ANAYASA §6.1).

Kiracının kayıtlarına bağlı türler (koleksiyon, bağlantı) biçim doğrulamasından sonra kiracıda denetlenir.
`ContextValidator` uygulaması (MP adım 3): harness ve pazaryerinin kurulumu aynı doğrulayıcıyı kullanır.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, create_model

from hisar_core.errors import AppError
from hisar_core.headers import REF_SCHEMA_KEY
from modules.connections.contract import ToolCatalog
from modules.harness.contract import ConfigField, ConfigSchema
from modules.knowledge.contract import Library


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _text(f: ConfigField) -> tuple[Any, dict[str, Any]]:
    return str, {"max_length": f.max_length}


def _number(f: ConfigField) -> tuple[Any, dict[str, Any]]:
    return float, {"ge": f.minimum, "le": f.maximum}


def _select(f: ConfigField) -> tuple[Any, dict[str, Any]]:
    return Literal[f.options], {}


# Alan türü → (Python türü, Field kısıtları). Yeni tür: contract.FIELD_TYPES + buraya bir satır.
FIELD_BUILDERS: dict[str, Callable[[ConfigField], tuple[Any, dict[str, Any]]]] = {
    "text": _text,
    "number": _number,
    "boolean": lambda f: (bool, {}),
    "select": _select,
    "collection": lambda f: (UUID, {"json_schema_extra": {REF_SCHEMA_KEY: "collection"}}),
    "connection": lambda f: (str, {"json_schema_extra": {REF_SCHEMA_KEY: "connection"}}),
}


def _invalid(keys: list[str]) -> AppError:
    return AppError("config_invalid", 422, "Yapılandırma geçersiz", [{"field": k, "issue": "invalid"} for k in keys])


def context_model(schema: ConfigSchema) -> type[BaseModel]:
    fields: dict[str, Any] = {}
    for f in schema.fields:
        typ, extra = FIELD_BUILDERS[f.type](f)
        extra = {k: v for k, v in extra.items() if v is not None}
        if f.required:
            fields[f.key] = (typ, Field(..., title=f.label, description=f.help or None, **extra))
        else:
            fields[f.key] = (typ | None, Field(f.default, title=f.label, description=f.help or None, **extra))
    return create_model("AgentContext", __base__=_Strict, **fields)


def json_schema(schema: ConfigSchema) -> dict[str, Any]:
    """Panelin ve Agent Protocol'ün (`context_schema`) okuduğu JSON Schema."""
    return context_model(schema).model_json_schema()


async def validate_context(tenant_id: UUID, schema: ConfigSchema, values: Mapping[str, object],
                           library: Library, tools: ToolCatalog) -> dict[str, object]:
    """Kiracının değerleri: biçim (Pydantic) + kiracıdaki kayıtlar. Geçersizse 422 `config_invalid`, alan adıyla;
    değer metne dökülmez (içerik loglanmaz, ANAYASA §7.4)."""
    try:
        clean = context_model(schema).model_validate(dict(values)).model_dump()
    except ValidationError as e:
        keys = sorted({str(err["loc"][0]) for err in e.errors() if err["loc"]})
        raise _invalid(keys) from None
    async def exists(f: ConfigField, v: object) -> bool:
        if f.type == "collection":
            return isinstance(v, UUID) and bool((await library.collection_grants(tenant_id, (v,)))[0])
        if f.type == "connection":
            return bool(await tools.approved(tenant_id, (str(v),)))
        return True

    bad = [f.key for f in schema.fields if clean.get(f.key) is not None and not await exists(f, clean[f.key])]
    if bad:
        raise _invalid(bad)
    return clean


class PydanticContextValidator:
    """`ContextValidator`: kiracının kayıtlarına (koleksiyon, onaylı bağlantı) sözleşmelerle bakar."""

    def __init__(self, library: Library, tools: ToolCatalog) -> None:
        self._library, self._tools = library, tools

    async def validate(self, tenant_id: UUID, schema: ConfigSchema, values: Mapping[str, object]) -> dict[str, object]:
        return await validate_context(tenant_id, schema, values, self._library, self._tools)

    def json_schema(self, schema: ConfigSchema) -> dict[str, Any]:
        return json_schema(schema)
