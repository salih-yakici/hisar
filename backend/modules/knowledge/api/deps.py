"""knowledge uçlarının bağımlılıkları: arama servisi ve servis belirteci sürecin bileşiminden (`app.state`); iç uçları
yalnızca portal-api, agent-service ve runs-worker çağırır (çağıran başına servis belirteci, docs/03, SG F1.4)."""
from fastapi import Request

from hisar_core.errors import AppError
from hisar_core.org_token import ORG_TOKEN_HEADER
from hisar_core.service_token import CALLER_KEY_HEADER, require_service_token
from modules.knowledge.services.search_service import SearchService
from modules.platform.contract import ApiKeyIdentity


async def require_service(request: Request) -> None:
    await require_service_token(lambda: request.app.state.service_tokens)(request)


def caller_key(request: Request) -> str:
    """Çağıranın müşteri anahtarı başlığı (tek okuma; rag-service'in sorgu gömmesi de bunu kullanır). Başlık yalnızca
    servis belirteci doğrulanmış isteklerde okunur."""
    key = request.headers.get(CALLER_KEY_HEADER, "").strip()
    if not key:
        raise AppError("validation_error", 422, "Çağıranın anahtarı (X-Hisar-Caller-Key) gerekli")
    return key


async def get_caller(request: Request) -> ApiKeyIdentity:
    """Çağıranın müşteri anahtarı (SG F0): kurum ve kullanıcı grupları buradan; LiteLLM'de anahtarın kendisiyle
    doğrulanır (takım = kurum, kurum etkin). İstek gövdesindeki kuruma ya da gruplara güvenilmez."""
    identity = await request.app.state.api_keys.authenticate(caller_key(request))
    if identity.needs_org_token:        # portal kullanıcısı: gruplar Keycloak'ın belirtecinden (SG F2)
        identity = identity.bound_to(await request.app.state.org_tokens.verify(request.headers.get(ORG_TOKEN_HEADER)))
    return identity


def get_search_service(request: Request) -> SearchService:
    """Süreç her istek için kurar (sorgu gömmesinin anahtarı isteğe bağlı)."""
    return request.app.state.search_service(request)
