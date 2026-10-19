"""Anahtar → doğrulanmış çağıran (docs/03). Doğrulama platformun `ApiKeys` sözleşmesi (LiteLLM'de geçerli + takımı
iddia ettiği kiracının takımı, Z9 + kiracı etkin); burada yalnızca meta verinin harness için yorumu."""
import re
import uuid

from hisar_core.errors import AppError
from modules.harness.domain.caller import CallerKey
from modules.platform.contract import ApiKeys

_GROUP = re.compile(r"[a-z0-9][a-z0-9_-]{0,40}")


class CallerService:
    def __init__(self, keys: ApiKeys) -> None:
        self._keys = keys

    async def authenticate(self, key: str) -> CallerKey:
        identity = await self._keys.authenticate(key)
        meta = identity.metadata
        purpose = _purpose(meta.get("purpose"))
        embed = meta.get("embed") if purpose == "embed" and isinstance(meta.get("embed"), dict) else {}
        assistant = embed.get("assistant") if isinstance(embed.get("assistant"), str) else None
        if purpose == "embed" and not assistant:        # bozuk gömme anahtarı hiçbir şey çağırmaz
            raise AppError("invalid_api_key", 401, "API anahtarı geçersiz")
        return CallerKey(key=key, tenant_id=identity.tenant_id, alias=identity.alias, team_id=identity.team_id,
                         user_groups=_groups(meta.get("user_groups")), purpose=purpose,
                         embed_assistant=assistant, embed_restricted=embed.get("restricted") is True,
                         user=_user(meta.get("user")) if purpose in ("portal-chat", "task") else None,
                         manager=purpose in ("portal-chat", "task") and meta.get("manager") is True,
                         task_id=_task(meta.get("task_id")) if purpose == "task" else None,
                         task_level=_level(meta.get("task_level")) if purpose == "task" else 0)


def _groups(raw: object) -> tuple[str, ...]:
    """metadata.user_groups yalnızca master key'le yazılır (portal sohbet anahtarı); biçim yine denetlenir."""
    if not isinstance(raw, list):
        return ()
    return tuple(g for g in raw if isinstance(g, str) and _GROUP.fullmatch(g))[:20]


def _user(raw: object) -> str | None:
    return raw if isinstance(raw, str) and 0 < len(raw) <= 200 else None


def _purpose(raw: object) -> str | None:
    return raw if raw in ("portal-chat", "embed", "task") else None


def _level(raw: object) -> int:
    return raw if isinstance(raw, int) and not isinstance(raw, bool) and 0 <= raw <= 2 else 0


def _task(raw: object) -> str | None:
    try:
        return str(uuid.UUID(str(raw))) if raw else None
    except ValueError:
        return None
