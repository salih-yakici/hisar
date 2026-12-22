"""Model kataloğu (ADR-026, ANAYASA §7.5): roller, model türü ve durumu, `Model`, `ModelCatalog`."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum
from typing import Any

from modules.inference.contract.reasoning import ReasoningSpec
from modules.inference.contract.sampling import SamplingParam
from modules.inference.contract.vision import VisionSpec

ROLES = ("strong", "medium", "judge", "embedding", "reranker", "guard", "stt", "tts")
# reranker / guard / stt / tts isteğe bağlı (yerelde yok; ses rolü yoksa ses uçları kapalı, ADR-088)
REQUIRED_ROLES = ("strong", "medium", "judge", "embedding")
# Kurumun anahtarıyla çağrılır → takım izninde olmalı (customer = true); reranker: arama (RR K1); stt / tts: ses API'si
TENANT_ROLES = (*REQUIRED_ROLES, "reranker", "stt", "tts")
ASSISTANT_ROLES = ("strong", "medium")   # kurumun asistanda seçebileceği roller (bugün; c, §15.10)
# API'de müşteriye gösterilen roller (model sayfası, MH); reranker yalnızca ad: aramada kullanılır, /v1/rerank yok
API_ROLES = ("strong", "medium", "embedding", "stt", "tts", "reranker")
BACKENDS = ("vllm", "ollama")
CURRENCIES = ("TRY", "USD", "EUR")


class ModelKind(StrEnum):
    CHAT = "chat"
    EMBEDDING = "embedding"
    RERANK = "rerank"
    TRANSCRIPTION = "transcription"
    SPEECH = "speech"


KINDS = tuple(ModelKind)
# Ses modelleri (ADR-088): bağlam yok; fiyat price_in tek birim (transcription: 1 dakika, speech: 1M karakter);
# `family` modele özgü bağdaştırıcıyı seçer (voice modülü)
AUDIO_KINDS = (ModelKind.TRANSCRIPTION, ModelKind.SPEECH)


@dataclass(frozen=True)
class AvailableModel:
    """Kurumun asistanda seçebileceği model: rol saklanır, ekranda modelin gerçek adı görünür (H18 K1, TL)."""
    role: str
    name: str                   # dışarıya görünen ad, ör. "hisar-qwen3.8-27b"
    context: int
    sampling: tuple[SamplingParam, ...] = ()    # asistanın Gelişmiş bölümü (MAY); şemasız modelde boş
    reasoning: ReasoningSpec | None = None      # düşünme seviyesi seçimi (RE); yeteneği olmayan modelde None
    vision: VisionSpec | None = None            # resim girdisi (GR); görmesiz modelde None


@dataclass(frozen=True)
class ApiModel:
    """Müşterinin API'de gördüğü model (portal model sayfası, MH): rol, dışarıya görünen ad, tür, bağlam, boy."""
    role: str
    name: str
    kind: ModelKind
    context: int | None         # ses türlerinde (AUDIO_KINDS) None
    dimensions: int | None      # yalnızca gömme modelinde


class ModelCatalogError(ValueError):
    pass


class ModelState(StrEnum):
    """`models.toml` `state` (ADR-026 eki); yazılmazsa açık."""
    ACTIVE = "active"           # çalışır: geçitte kayıtlı, GPU servisi var, fiyatlanır
    STANDBY = "standby"         # diskte, kapalı: açılışa hazır (tam alan kuralları), pay toplamına girmez
    RETIRED = "retired"         # kaldırıldı: ad yeniden kullanılmaz, müşteri modelinde yerine geçen ad zorunlu


@dataclass(frozen=True)
class Model:
    key: str                    # models.toml anahtarı, ör. "qwen3.8-27b"
    name: str                   # dışarıya görünen ad, ör. "hisar-qwen3.8-27b"
    kind: ModelKind
    customer: bool
    spec: dict[str, Any] = field(default_factory=dict[str, Any], compare=False, hash=False)
    price_in: float = 0.0       # liste fiyatı, 1M girdi tokeni (models.toml [pricing].currency); ses: AUDIO_KINDS
    price_out: float = 0.0      # liste fiyatı, 1M çıktı tokeni; ses modelinde 0
    context: int = 8192         # bağlam (token): vLLM --max-model-len / Ollama num_ctx; ajan bütçesi (ADR-032); ses: 0
    state: ModelState = ModelState.ACTIVE
    replacement: str | None = None      # emekli modelin yerine geçen açık modelin dışarıya görünen adı
    retired_on: date | None = None      # emeklilik tarihi (emekli modelde zorunlu)
    sampling: tuple[SamplingParam, ...] = ()    # asistanda ayarlanabilen parametreler (MAY; yalnızca sohbet modeli)
    reasoning: ReasoningSpec | None = None      # düşünme yeteneği (RE; yalnızca sohbet modeli)
    vision: VisionSpec | None = None            # resim girdisi (GR; yalnızca sohbet modeli)


def gpu_share_total(models: Iterable[Model]) -> float:
    """GPU bellek payı toplamı (vLLM `gpu_share`; payı olmayan model 0). Tek hesap: doğrulama, GPU dosyası, konsol."""
    return sum(float(m.spec.get("gpu_share", 0)) for m in models)


@dataclass(frozen=True)
class ModelCatalog:
    prefix: str
    backend: str
    models: dict[str, Model]
    roles: dict[str, Model]
    # Rolün kendi adı (ör. judge → "hisar-judge"): aynı modele gider, kullanım/harcama ayrı satırda görünür
    aliases: dict[str, str] = field(default_factory=dict[str, str])
    currency: str = "TRY"       # fiyat, bütçe ve harcama birimi (tek platform para birimi, ADR-030)
    # Yedek rol (ADR-050): rol cevap üretemezse ajan bir kez bunu dener; aynı modele gidiyorsa yedek yok
    fallbacks: dict[str, str] = field(default_factory=dict[str, str])
    previous_prefixes: tuple[str, ...] = ()     # eski önekler (kullanım geçmişi birleştirmesi, H18: bp → hisar)
    # Beklemedeki ve emekli modeller (anahtar → model). `models` yalnızca açık modeller: rol, takma ad ve yedek yalnızca
    # açık modeli gösterir (ayrıştırma reddeder)
    inactive: dict[str, Model] = field(default_factory=dict[str, Model])

    def name(self, role: str) -> str:
        """Rolün dışarıya görünen model adı. Tanımsız rol yapılandırma hatasıdır (açılışta yakalanır)."""
        try:
            model = self.roles[role]
        except KeyError:
            raise ModelCatalogError(f"'{role}' rolü {self.backend} için tanımlı değil (models.toml)") from None
        return self.aliases.get(role, model.name)

    def fallback(self, role: str) -> str | None:
        """Rolün yedeğinin dışarıya görünen adı; tanımsız ya da aynı modele gidiyorsa None."""
        other = self.fallbacks.get(role)
        if other is None or self.roles[other].key == self.roles[role].key:
            return None
        return self.name(other)

    def model(self, role: str) -> Model:
        self.name(role)                 # tanımsızsa aynı hata
        return self.roles[role]

    def dimensions(self, role: str = "embedding") -> int:
        """Gömme rolünün vektör boyu (models.toml `dimensions`; göçlerdeki `vector(N)` buna eşit)."""
        return int(self.model(role).spec["dimensions"])

    def has(self, role: str) -> bool:
        return role in self.roles

    def context_of(self, name: str) -> int | None:
        """Dışarıya görünen ad (takma ad dahil) → bağlam (token); bilinmeyen ad None (ADR-032)."""
        for role, alias in self.aliases.items():
            if alias == name:
                return self.roles[role].context
        return next((m.context for m in self.models.values() if m.name == name), None)

    @property
    def gpu_share_total(self) -> float:
        """Açık modellerin GPU bellek payı toplamı (beklemedeki model sayılmaz)."""
        return gpu_share_total(self.models.values())

    def inactive_model(self, name: str) -> Model | None:
        """Dışarıya görünen ad → beklemedeki ya da emekli model; açık ya da bilinmeyen ad None."""
        return next((m for m in self.inactive.values() if m.name == name), None)

    def known_names(self) -> set[str]:
        """Katalogdaki bütün dışarıya görünen adlar: açık, beklemedeki ve emekli modeller ile takma adlar."""
        models = [*self.models.values(), *self.inactive.values()]
        return {m.name for m in models} | set(self.aliases.values())

    def legacy_names(self) -> dict[str, str]:
        """Eski önekli ad → güncel ad (bilinen her ad, `known_names`): kullanım geçmişi güncel ada birleşir."""
        return {f"{old}-{name.removeprefix(self.prefix + '-')}": name
                for old in self.previous_prefixes for name in sorted(self.known_names())}

    def available_models(self, tenant_id: object) -> list[AvailableModel]:
        """Kurumun asistanda seçebileceği modeller (yerel, `customer = true`). Kiracı parametresi kurum bazlı açma
        için (§16, b); bugün her kurum aynı listeyi görür."""
        return [AvailableModel(role, self.name(role), self.roles[role].context, self.roles[role].sampling,
                               self.roles[role].reasoning, self.roles[role].vision)
                for role in ASSISTANT_ROLES if role in self.roles and self.roles[role].customer]

    def image_side(self) -> int | None:
        """Yüklenen resmin küçültüleceği uzun kenar (piksel; GR teslim notu 9): açık görme modellerinin en büyük
        `max_side`'ı (yükleme hedef modeli bilmez, ADR-038 eki). Görme modeli yoksa None."""
        return max((m.vision.max_side for m in self.models.values() if m.vision is not None), default=None)

    def api_models(self, tenant_id: object) -> list[ApiModel]:
        """Müşterinin API'de gördüğü modeller: `API_ROLES` içinden katalogda olan ve `customer = true` roller (ses ve
        yeniden sıralama rolü yalnızca katalogda varsa). Kiracı parametresi `available_models` gibi (§16, b)."""
        return [self._api_model(role) for role in API_ROLES if role in self.roles and self.roles[role].customer]

    def _api_model(self, role: str) -> ApiModel:
        model = self.roles[role]
        return ApiModel(role, self.name(role), model.kind, None if model.kind in AUDIO_KINDS else model.context,
                        self.dimensions(role) if model.kind is ModelKind.EMBEDDING else None)

    def name_of(self, key: str) -> str | None:
        """Koruma modeli seçimi (KS, ANAYASA §7.5 istisnası: operatör kayıtlı modeli adıyla seçer): `models.toml`
        anahtarı → açık müşteri sohbet modelinin dışarıya görünen adı; beklemede, emekli, iç ya da sohbet dışı
        modelde ve bilinmeyen anahtarda None."""
        m = self.models.get(key)
        return m.name if m is not None and m.kind == ModelKind.CHAT and m.customer else None

    def judge_choices(self) -> list[Model]:
        """Koruma modeli olarak seçilebilecek modeller: açık müşteri sohbet modelleri (`name_of` ile aynı kural)."""
        return [m for k, m in sorted(self.models.items()) if self.name_of(k) is not None]

    def customer_names(self) -> list[str]:
        """Kurum takımlarının çağırabileceği modeller (LiteLLM takım izni), müşteri modeline giden takma adlar dahil."""
        names = {m.name for m in self.models.values() if m.customer}
        names |= {alias for role, alias in self.aliases.items() if self.roles[role].customer}
        return sorted(names)
