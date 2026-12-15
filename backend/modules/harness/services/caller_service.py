"""Anahtar → doğrulanmış çağıran (docs/03). Doğrulama platformun `ApiKeys` sözleşmesi (LiteLLM'de geçerli + takımı
iddia ettiği kiracının takımı, Z9 + kiracı etkin); burada yalnızca meta verinin harness için yorumu."""
import uuid

from hisar_core.errors import AppError
from hisar_core.json_values import is_object
from modules.harness.domain.caller import CallerKey
from modules.harness.domain.tasks import FULL
from modules.platform.contract import PHONE_PURPOSE, ApiKeys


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
        phone_key = purpose == PHONE_PURPOSE         # kişisiz, grupsuz, yöneticisiz; kanal her zaman ses (run_context)
        phone = phone if phone_key and is_object(phone := meta.get("phone")) else {}
        bound = bound if isinstance(bound := phone.get("assistant"), str) and bound else None
        person = _phone_user(meta.get("user")) if phone_key else None
        if (purpose == "embed" and not assistant) or (phone_key and not (bound and person)):
            raise AppError("invalid_api_key", 401, "API anahtarı geçersiz")   # bozuk bağlı anahtar hiçbir şey çağırmaz
        return CallerKey(key=key, tenant_id=identity.tenant_id, alias=identity.alias, team_id=identity.team_id,
                         user_groups=() if phone_key else identity.user_groups, purpose=purpose,
                         embed_assistant=assistant, embed_restricted=embed.get("restricted") is True,
                         phone_assistant=bound,
                         user=_user(meta.get("user")) if purpose in ("portal-chat", "task") else person,
                         manager=purpose in ("portal-chat", "task") and meta.get("manager") is True,
                         task_id=_task(meta.get("task_id")) if purpose == "task" else None,
                         task_level=_level(meta.get("task_level")) if purpose == "task" else 0,
                         background=background)


END_USER_MAX = 200          # meta verideki son kullanıcı kimliği


def _user(raw: object) -> str | None:
    return raw if isinstance(raw, str) and 0 < len(raw) <= END_USER_MAX else None


def _phone_user(raw: object) -> str | None:
    """Telefon anahtarının kişisi: yalnızca `phone:<numara kimliği>` (platform yazar; portal kişisi olamaz)."""
    return _user(raw) if isinstance(raw, str) and raw.startswith("phone:") and raw != "phone:" else None


def _purpose(raw: object) -> str | None:
    return raw if raw in ("portal-chat", "portal-job", "embed", "task", PHONE_PURPOSE) else None


def _level(raw: object) -> int:
    return raw if isinstance(raw, int) and not isinstance(raw, bool) and 0 <= raw <= FULL else 0


def _task(raw: object) -> str | None:
    try:
        return str(uuid.UUID(str(raw))) if raw else None
    except ValueError:
        return None
