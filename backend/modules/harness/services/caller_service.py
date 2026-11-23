"""Anahtar → doğrulanmış çağıran (docs/03). Doğrulama platformun `ApiKeys` sözleşmesi (LiteLLM'de geçerli + takımı
iddia ettiği kiracının takımı, Z9 + kiracı etkin); burada yalnızca meta verinin harness için yorumu."""
import uuid

from hisar_core.errors import AppError
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.json_shapes import is_object
from modules.harness.domain.tasks import FULL
from modules.platform.contract import ApiKeys


class CallerService:
    def __init__(self, keys: ApiKeys) -> None:
        self._keys = keys

    async def authenticate(self, key: str) -> CallerKey:
        identity = await self._keys.authenticate(key)
        meta = identity.metadata
        purpose = _purpose(meta.get("purpose"))
        background = purpose == "portal-job"            # kullanıcısız portal işi: sohbet gibi, belirteçsiz (K3)
        purpose = "portal-chat" if background else purpose
        embed = embed if purpose == "embed" and is_object(embed := meta.get("embed")) else {}
        assistant = assistant if isinstance(assistant := embed.get("assistant"), str) else None
        if purpose == "embed" and not assistant:        # bozuk gömme anahtarı hiçbir şey çağırmaz
            raise AppError("invalid_api_key", 401, "API anahtarı geçersiz")
        return CallerKey(key=key, tenant_id=identity.tenant_id, alias=identity.alias, team_id=identity.team_id,
                         user_groups=identity.user_groups, purpose=purpose,
                         embed_assistant=assistant, embed_restricted=embed.get("restricted") is True,
                         user=_user(meta.get("user")) if purpose in ("portal-chat", "task") else None,
                         manager=purpose in ("portal-chat", "task") and meta.get("manager") is True,
                         task_id=_task(meta.get("task_id")) if purpose == "task" else None,
                         task_level=_level(meta.get("task_level")) if purpose == "task" else 0,
                         background=background)


END_USER_MAX = 200          # meta verideki son kullanıcı kimliği


def _user(raw: object) -> str | None:
    return raw if isinstance(raw, str) and 0 < len(raw) <= END_USER_MAX else None


def _purpose(raw: object) -> str | None:
    return raw if raw in ("portal-chat", "portal-job", "embed", "task") else None


def _level(raw: object) -> int:
    return raw if isinstance(raw, int) and not isinstance(raw, bool) and 0 <= raw <= FULL else 0


def _task(raw: object) -> str | None:
    try:
        return str(uuid.UUID(str(raw))) if raw else None
    except ValueError:
        return None
