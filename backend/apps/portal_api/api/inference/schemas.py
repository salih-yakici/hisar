"""inference router'larının şemaları (M6 adım 6; ortak olanlar `apps/portal_api/api/schemas.py`)."""


from apps.portal_api.api.schemas import OutModel
from modules.inference.contract import ReasoningEffort, SamplingName


class SamplingParamOut(OutModel):
    """Modelin asistanda açtığı örnekleme parametresi (MAY): aralık, öneri (`default`), adım."""
    name: SamplingName
    integer: bool
    low: float
    high: float
    default: float
    step: float | None = None


class ReasoningOut(OutModel):
    """Modelin düşünme yeteneği (RE): seçilebilen seviyeler (azdan çoğa), alan boşken sunucunun uyguladığı seviye
    (`default`) ve yeni asistanın ön değeri (`suggested`)."""
    levels: list[ReasoningEffort]
    default: ReasoningEffort
    suggested: ReasoningEffort


class VisionOut(OutModel):
    """Modelin resim girdisi (GR): istek başına en çok resim. Küçültme kenarı ve jeton tahmini sunucuda kalır."""
    max_images: int


class AvailableModelOut(OutModel):
    """Kurumun asistanda ve playground'da seçebileceği model: rol saklanır, ekranda modelin gerçek adı (H18).
    `sampling`: asistanın Gelişmiş bölümünün alanları (MAY); şemasız modelde boş liste. `reasoning`: Davranış
    adımındaki düşünme seçimi (RE); yeteneği olmayan modelde null (alan görünmez). `vision`: modelin resim girdisi
    (GR); görmesiz modelde null (ek düğmesi resim kabul etmez)."""
    role: str
    name: str
    context: int
    sampling: list[SamplingParamOut] | None = None
    reasoning: ReasoningOut | None = None
    vision: VisionOut | None = None
