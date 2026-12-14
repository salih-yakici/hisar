"""inference router'larının şemaları (M6 adım 6; ortak olanlar `apps/portal_api/api/schemas.py`)."""


from apps.portal_api.api.schemas import OutModel
from modules.inference.contract import SamplingName


class SamplingParamOut(OutModel):
    """Modelin asistanda açtığı örnekleme parametresi (MAY): aralık, öneri (`default`), adım."""
    name: SamplingName
    integer: bool
    low: float
    high: float
    default: float
    step: float | None = None


class AvailableModelOut(OutModel):
    """Kurumun asistanda ve playground'da seçebileceği model: rol saklanır, ekranda modelin gerçek adı (H18).
    `sampling`: asistanın Gelişmiş bölümünün alanları (MAY); şemasız modelde boş liste."""
    role: str
    name: str
    context: int
    sampling: list[SamplingParamOut] | None = None
