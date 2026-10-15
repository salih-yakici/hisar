"""knowledge uçlarının bağımlılıkları: arama servisi ve servis belirteci sürecin bileşiminden (`app.state`); iç uçları
yalnızca portal-api ve agent-service çağırır (servis belirteci, docs/03)."""
from fastapi import Request

from hisar_core.service_token import require_service_token
from modules.knowledge.services.search_service import SearchService


async def require_service(request: Request) -> None:
    await require_service_token(lambda: request.app.state.service_token)(request)


def get_search_service(request: Request) -> SearchService:
    """Süreç her istek için kurar (sorgu gömmesinin anahtarı isteğe bağlı)."""
    return request.app.state.search_service(request)
