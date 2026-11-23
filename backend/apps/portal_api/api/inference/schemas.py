"""inference router'larının şemaları (M6 adım 6; ortak olanlar `apps/portal_api/api/schemas.py`)."""


from apps.portal_api.api.schemas import OutModel


class AvailableModelOut(OutModel):
    """Kurumun asistanda ve playground'da seçebileceği model: rol saklanır, ekranda modelin gerçek adı (H18)."""
    role: str
    name: str
    context: int
