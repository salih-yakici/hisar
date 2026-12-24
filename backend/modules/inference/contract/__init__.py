"""inference sözleşmesi (ANAYASA §2, B2; H18, ADR-057): model kataloğu ve gömme.

Model adlarının tek kaynağı `infra/models.toml` (ADR-026, ANAYASA §7.5). Kod yalnızca ROL adını bilir (`strong`,
`embedding`…); `ModelCatalog.name(rol)` ortamın arka ucuna (MODEL_BACKEND: vllm | ollama) göre dışarıya görünen adı
döner — önek + model anahtarı, ör. `hisar-qwen3.8-27b`. Katalog süreç başına bir kez okunur; uygulamayı bağlama
dosyaları verir (`modules.inference.adapters.toml_catalog.catalog`).

Modelin durumu (`ModelState`, ADR-026 eki): açık model çalışır (geçit, GPU, fiyat, takım izni); beklemedeki model
diskte durur, açılışa hazırdır; emekli model kaldırılmıştır. `ModelCatalog.models` yalnızca açık modellerdir, diğerleri
`ModelCatalog.inactive`'te (sohbet ucunun açık hatası, kullanım geçmişi, konsol).

Örnekleme parametreleri (MAY, ADR-026 eki): sohbet modeli `models.toml`'da asistanda ayarlanabilen parametreleri,
aralığını ve önerisini bildirir (`Model.sampling`); adlar kapalı listeden (`SamplingName`). Değer temizleme kuralı tek
yerde: `clean_sampling` (studio kayıtta katı, harness çağrıda yumuşak kullanır).

Düşünme seviyesi (RE, ADR-026 eki): sohbet modeli desteklediği seviyeleri, sunucu varsayılanını ve yeni asistanın ön
değerini bildirir (`Model.reasoning`, `ReasoningSpec`); adlar kapalı listeden (`ReasoningEffort`). Temizleme kuralı
tek yerde: `clean_reasoning`.

Görsel girdi (GR, ADR-026 eki): sohbet modeli resim kabul ettiğini ve sınırlarını bildirir (`Model.vision`,
`VisionSpec`); yükleme kenarı tek kuralla `ModelCatalog.image_side`.

Sözleşme paketi (studio, knowledge gibi; 400 satır sınırı, RE adım 1): alt dosyalar aynı kurala tabidir (yalnızca
stdlib, hisar_core, öteki sözleşmeler). Öteki modüller ve süreçler yalnızca `modules.inference.contract` import eder;
kök, bölmeden önceki `contract.py`'nin bütün üst düzey adlarını dışa aktarır.

- `catalog.py`: roller, model türü ve durumu, `Model`, `ModelCatalog`.
- `sampling.py`: örnekleme parametreleri ve temizleme kuralı (MAY).
- `reasoning.py`: düşünme seviyesi, modelin yeteneği ve temizleme kuralı (RE).
- `vision.py`: görsel girdi yeteneği (GR).
- `gateways.py`: gömme, yeniden sıralama, ses ve tek seferlik sohbet geçitleri.
- `pricing.py`: fiyat yüzeyi (ops-api).
"""
from modules.inference.contract.catalog import (
    API_ROLES,
    ASSISTANT_ROLES,
    AUDIO_KINDS,
    BACKENDS,
    CURRENCIES,
    KINDS,
    REQUIRED_ROLES,
    ROLES,
    TENANT_ROLES,
    ApiModel,
    AvailableModel,
    Model,
    ModelCatalog,
    ModelCatalogError,
    ModelKind,
    ModelState,
    gpu_share_total,
)
from modules.inference.contract.gateways import (
    AudioGateway,
    AudioStream,
    ChatGateway,
    EmbeddingGateway,
    EmbeddingUnavailableError,
    RerankGateway,
    RerankUnavailableError,
    SpeakerRegistry,
    SpeechStreamer,
)
from modules.inference.contract.pricing import (
    ModelPrice,
    PriceChange,
    Pricing,
)
from modules.inference.contract.reasoning import (
    ReasoningEffort,
    ReasoningSpec,
    clean_reasoning,
)
from modules.inference.contract.sampling import (
    SAMPLING_BOUNDS,
    SamplingName,
    SamplingParam,
    clean_sampling,
)
from modules.inference.contract.vision import VisionSpec

__all__ = [
    "API_ROLES",
    "ASSISTANT_ROLES",
    "AUDIO_KINDS",
    "ApiModel",
    "AudioGateway",
    "AudioStream",
    "AvailableModel",
    "BACKENDS",
    "CURRENCIES",
    "ChatGateway",
    "EmbeddingGateway",
    "EmbeddingUnavailableError",
    "KINDS",
    "Model",
    "ModelCatalog",
    "ModelCatalogError",
    "ModelKind",
    "ModelPrice",
    "ModelState",
    "PriceChange",
    "Pricing",
    "REQUIRED_ROLES",
    "ReasoningEffort",
    "ReasoningSpec",
    "ROLES",
    "RerankGateway",
    "RerankUnavailableError",
    "SAMPLING_BOUNDS",
    "SamplingName",
    "SamplingParam",
    "SpeakerRegistry",
    "SpeechStreamer",
    "TENANT_ROLES",
    "VisionSpec",
    "clean_reasoning",
    "clean_sampling",
    "gpu_share_total",
]
