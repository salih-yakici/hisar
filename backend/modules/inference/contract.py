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
"""
from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from typing import Any, Protocol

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


class SamplingName(StrEnum):
    """Asistanda ayarlanabilen örnekleme parametresi (vLLM / OpenAI sözlüğü; MAY). Model hangilerini açtığını
    models.toml'da seçer; yeni ad önce ön yüz satırı, sonra burada (enum ekleme kuralı)."""
    TOP_P = "top_p"
    TOP_K = "top_k"
    MIN_P = "min_p"
    PRESENCE_PENALTY = "presence_penalty"
    FREQUENCY_PENALTY = "frequency_penalty"
    REPETITION_PENALTY = "repetition_penalty"


# Ad → (tamsayı mı, alt sınır, üst sınır; ikisi dahil): vLLM'in geçerli aralığının alt kümesi (top_p ve
# repetition_penalty 0'dan büyük; top_k'nın kapatma değeri -1 asistanda yok). models.toml aralığı bunun içinde olmalı.
SAMPLING_BOUNDS: dict[SamplingName, tuple[bool, float, float]] = {
    SamplingName.TOP_P: (False, 0.01, 1.0),
    SamplingName.TOP_K: (True, 1, 1000),
    SamplingName.MIN_P: (False, 0.0, 1.0),
    SamplingName.PRESENCE_PENALTY: (False, -2.0, 2.0),
    SamplingName.FREQUENCY_PENALTY: (False, -2.0, 2.0),
    SamplingName.REPETITION_PENALTY: (False, 0.01, 2.0),
}


@dataclass(frozen=True)
class SamplingParam:
    """Modelin asistanda açtığı bir örnekleme parametresi (models.toml `[…models."<anahtar>".sampling]`)."""
    name: SamplingName
    integer: bool
    low: float
    high: float
    default: float          # modelin önerisi (generation_config.json / model kartı); ekranda "Önerilen"
    step: float | None = None


def clean_sampling(values: Mapping[str, object], params: Sequence[SamplingParam]
                   ) -> tuple[dict[str, float | int], tuple[str, ...]]:
    """(geçerli değerler, düşenlerin adları): şemada olmayan ad, sayı olmayan (bool dahil), aralık dışı ya da
    tamsayı alanda kesirli değer düşer. Tamsayı alanda değer `int`, ötekinde `float` döner."""
    schema = {p.name.value: p for p in params}
    kept: dict[str, float | int] = {}
    dropped: list[str] = []
    for name, value in values.items():
        param = schema.get(name)
        if param is None or isinstance(value, bool) or not isinstance(value, int | float):
            dropped.append(name)
        elif not param.low <= value <= param.high or (param.integer and not float(value).is_integer()):
            dropped.append(name)        # NaN karşılaştırmada düşer
        else:
            kept[name] = int(value) if param.integer else float(value)
    return kept, tuple(dropped)


@dataclass(frozen=True)
class AvailableModel:
    """Kurumun asistanda seçebileceği model: rol saklanır, ekranda modelin gerçek adı görünür (H18 K1, TL)."""
    role: str
    name: str                   # dışarıya görünen ad, ör. "hisar-qwen3.8-27b"
    context: int
    sampling: tuple[SamplingParam, ...] = ()    # asistanın Gelişmiş bölümü (MAY); şemasız modelde boş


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
        return [AvailableModel(role, self.name(role), self.roles[role].context, self.roles[role].sampling)
                for role in ASSISTANT_ROLES if role in self.roles and self.roles[role].customer]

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


class EmbeddingUnavailableError(Exception):
    """Geçici: model yanıt vermedi / zaman aşımı. Yeniden denenebilir."""


class EmbeddingGateway(Protocol):
    """Gömme (`embedding` rolü). Anahtar, model ve boyut kurulumda bağlıdır; içerik loglanmaz (ADR-005)."""

    async def embed(self, texts: list[str], metadata: dict[str, str]) -> list[list[float]]:
        """Sırası girdiyle aynı vektörler. Geçici hata EmbeddingUnavailableError; boyut uyuşmazlığı RuntimeError."""
        ...


class RerankUnavailableError(Exception):
    """Yeniden sıralayıcı yanıt vermedi / zaman aşımı / beklenmeyen cevap. Arama RRF sırasıyla sürer (RR K2)."""


class RerankGateway(Protocol):
    """Yeniden sıralama (`reranker` rolü). Anahtar ve model kurulumda bağlıdır; içerik loglanmaz (ADR-005)."""

    async def rerank(self, query: str, documents: list[str]) -> list[float]:
        """Her dokümanın ilgililik puanı, girdiyle aynı sırada. Hata: RerankUnavailableError."""
        ...


# --- Ses (ADR-088): stt / tts rolleri için model geçidi ----------------------------------------------------------
@dataclass(frozen=True)
class AudioStream:
    """Geçitten gelen ses (TTS): parçalar akar; `aclose` bağlantıyı bırakır (yanıt bitince ya da kesilince)."""
    media_type: str
    chunks: AsyncIterator[bytes]
    aclose: Callable[[], Awaitable[None]]


class AudioGateway(Protocol):
    """Ses çağrıları kurum anahtarıyla (ADR-009); içerik loglanmaz. Hata AppError — eşleme geçit uygulamasında, ham
    geçit mesajı aktarılmaz (takım, bütçe, iç ad sızabilir)."""

    async def transcribe(self, key: str, model: str, audio: bytes, filename: str, content_type: str,
                         fields: Mapping[str, str | list[str]]) -> tuple[bytes, str]:
        """(gövde, içerik türü); gövde istenen biçimde (json, text, srt, vtt, verbose_json)."""
        ...

    async def speech(self, key: str, model: str, body: Mapping[str, object]) -> AudioStream: ...

# --- Fiyat (ADR-030 eki): liste fiyatı, 1M token, platform para biriminde; operatör konsolundan, geçmişli ----------


class ChatGateway(Protocol):
    """Tek seferlik, yapılandırılmış model çağrısı (SES S5: transkript analizi) kurum anahtarıyla (ADR-009); ajan
    döngüsü değil — ajan çağrıları harness'ta. Çıktı JSON şemasına uyar (OpenAI `response_format: json_schema`;
    vLLM ve Ollama LiteLLM'den destekler). İçerik loglanmaz. Hata AppError: gateway_unavailable (502), model_timeout
    (504), budget_exceeded / quota_exceeded (429), chat_model_not_allowed (403), gateway_rejected (400),
    invalid_model_output (502; şemaya uymayan yanıt)."""

    async def complete_json(self, key: str, model: str, system: str, user: str, schema: Mapping[str, object],
                            name: str, metadata: Mapping[str, str] | None = None) -> dict[str, Any]: ...


class SpeakerRegistry(Protocol):
    """TTS modelinin kendi ses kayıt defteri (ADR-088 eki, S4): kurum sesinin örneği onaydan sonra anlamsız adla
    yüklenir, seslendirmede yalnızca ad gider (LiteLLM'den). Yönetim çağrısı modele doğrudan (seslendirme değil,
    harcama yok). Hata: AppError(voice_engine_unavailable, 502)."""

    async def names(self) -> set[str]: ...

    async def upload(self, name: str, audio: bytes, filename: str, content_type: str, consent: str) -> None: ...

    async def delete(self, name: str) -> None:
        """Yoksa sessizce geçer."""
        ...


class SpeechStreamer(Protocol):
    """Akışlı TTS (ADR-089 ek 4): modelden ses parça parça, ilk parça hemen. LiteLLM `/audio/speech` sesi
    tamponladığından (ölçüldü: ilk bayt = toplam) ve geçiş ucunda kimlik doğrulama ücretli (Enterprise) olduğundan
    **zorunlu tek istisna** olarak modele doğrudan gidilir; diğer her model çağrısı LiteLLM'den. Anahtar ve bütçe
    çağıranda (voice) doğrulanır, harcama seslendirme kaydından. Çıktı: başlıksız 16 bit little-endian tek kanal PCM
    parçaları (`rate` Hz). Hata: AppError(speech_unavailable, 502)."""

    rate: int

    def stream(self, text: str, voice: str, speed: float | None = None) -> AsyncIterator[bytes]: ...


@dataclass(frozen=True)
class PriceChange:
    model: str
    price_in: float
    price_out: float
    currency: str
    changed_by: str
    reason: str
    changed_at: datetime


@dataclass(frozen=True)
class ModelPrice:
    model: str
    kind: ModelKind
    aliases: tuple[str, ...]           # aynı fiyatı taşıyan diğer adlar (ör. hisar-judge)
    price_in: float
    price_out: float
    initial_in: float                  # models.toml başlangıç değeri
    initial_out: float
    last_change: PriceChange | None    # None → hiç değiştirilmedi, models.toml fiyatı geçerli


class Pricing(Protocol):
    """Operatör konsolunun fiyat yüzeyi (ops-api). Değişiklik LiteLLM'e anında yazılır."""

    @property
    def currency(self) -> str: ...

    async def prices(self) -> list[ModelPrice]: ...

    async def history(self, model: str) -> list[PriceChange]:
        """Fiyatlanan model değilse AppError(not_found)."""
        ...

    async def set_price(self, model: str, price_in: float, price_out: float, reason: str,
                        actor: str) -> ModelPrice: ...

    async def sync(self) -> tuple[int, int, int]:
        """LiteLLM model listesini katalog + güncel fiyata eşitler: (eklenen, güncellenen, silinen)."""
        ...
