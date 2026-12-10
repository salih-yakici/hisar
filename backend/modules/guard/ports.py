"""guard modülünün portları (ANAYASA §4, §5): depo arayüzleri, saklanan kayıtlar (göç 0115), kiracı işlemi birimi
ve yargıç.

Kiracı depoları kiracıyı kurucuda alır ve her SQL'de `tenant_id` süzer (§7.1); bileşim tek `tenant_session` içinde
kurar. `policy` ve `rules` jsonb'nin biçimi guard alanınındır (`domain/policy.py`): depo JSON nesnesini aynen saklar
ve döner. Başka modülün verisi yalnızca dar okuma sözleşmesiyle: studio `GuardProfileReferences` (profili kullanan
asistan sayısı, silmede aynı işlemde).
"""
from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol
from uuid import UUID

from hisar_core.limits import Limit
from modules.guard.contract import Category, JudgeError, Side, Topic
from modules.guard.domain.engine import Judgement
from modules.platform.contract import AuditLog, Idempotency
from modules.studio.contract import GuardProfileReferences

JsonObject = Mapping[str, object]


class ProfileNameTakenError(Exception):
    """Kurumda aynı adlı (büyük / küçük harf duyarsız) profil var; servis kendi hata koduna çevirir."""


@dataclass(frozen=True)
class ProfileRecord:
    id: UUID
    name: str
    is_default: bool
    policy: JsonObject
    created_at: datetime
    updated_at: datetime
    updated_by: UUID | None


@dataclass(frozen=True)
class FloorRecord:
    rules: JsonObject
    updated_at: datetime
    updated_by: UUID | None
    protection_off: bool = False         # göç 0116: kurum anahtarı "Korumayı tamamen kapat" (KYR, ADR-104 Ek 6)


@dataclass(frozen=True)
class ActivityKey:
    """Etkinlik sayacının bir hücresi. `rule` yalnızca etiket; kural değeri ve konu metni yazılmaz (ADR-019 madde 5)."""
    day: date
    profile_id: UUID
    source: str
    side: str
    rule_kind: str
    rule: str
    outcome: str


@dataclass(frozen=True)
class ActivityCount:
    key: ActivityKey
    count: int


@dataclass(frozen=True)
class ModelChange:
    """Koruma modeli seçiminin bir satırı; `judge_model` None = kapalı."""
    judge_model: str | None
    changed_at: datetime
    changed_by: str


class GuardProfileRepository(Protocol):
    async def list(self) -> list[ProfileRecord]: ...
    async def get(self, profile_id: UUID) -> ProfileRecord | None: ...
    async def get_default(self) -> ProfileRecord | None: ...
    async def find(self, name: str) -> ProfileRecord | None:
        """Ada göre (büyük / küçük harf duyarsız)."""
        ...
    async def exists(self, profile_id: UUID) -> bool: ...
    async def count(self) -> int: ...
    async def create(self, name: str, policy: JsonObject, *, is_default: bool, actor: UUID | None) -> ProfileRecord:
        """Ad kurumda alınmışsa `ProfileNameTakenError`."""
        ...
    async def create_default(self, name: str, policy: JsonObject) -> ProfileRecord | None:
        """Varsayılan profili kurar; kurumda varsayılan ya da aynı ad zaten varsa (eşzamanlı ilk okuma dahil) hiçbir
        şey yazmadan None (`INSERT … ON CONFLICT DO NOTHING`)."""
        ...
    async def update(self, profile_id: UUID, name: str, policy: JsonObject, actor: UUID | None) -> ProfileRecord | None:
        """Profil yoksa None; ad alınmışsa `ProfileNameTakenError`."""
        ...
    async def set_default(self, profile_id: UUID) -> bool:
        """Varsayılanı bu profile taşır (aynı işlemde eskisi düşer); profil yoksa False."""
        ...
    async def delete(self, profile_id: UUID) -> bool: ...


class GuardFloorRepository(Protocol):
    async def get(self) -> FloorRecord | None: ...
    async def save(self, rules: JsonObject, actor: UUID | None) -> FloorRecord:
        """Kuralları yazar; kurum anahtarına (`protection_off`) dokunmaz."""
        ...
    async def set_protection(self, *, off: bool, empty_rules: JsonObject, actor: UUID | None) -> bool:
        """Kurum anahtarını yazar; satır yoksa `empty_rules` ile açar. Değer zaten aynıysa yazmaz ve False döner
        (eşzamanlı aynı istekte denetim kaydı bir kez)."""
        ...


class GuardActivityRepository(Protocol):
    async def add(self, keys: Sequence[ActivityKey]) -> None:
        """Her anahtar için sayaca bir ekler (aynı anahtar listede birden çoksa o kadar)."""
        ...
    async def since(self, day: date) -> list[ActivityCount]: ...


class GuardModelChanges(Protocol):
    """Kiracısız, yalnızca eklenir (göç 0115): geçerli seçim son satır."""
    async def latest(self) -> ModelChange | None: ...
    async def recent(self, limit: int) -> list[ModelChange]:
        """Son değişiklikler, yeniden eskiye."""
        ...
    async def record(self, judge_model: str | None, changed_by: str) -> ModelChange: ...


class GuardCheckUnit(Protocol):
    """Denetimin kiracı işlemi: guard tabloları + kısıtlar. guard-service'in kendi bileşimi bunu sağlar (studio ve
    denetim kaydına yetkisi yok)."""
    @property
    def guard_profiles(self) -> GuardProfileRepository: ...
    @property
    def guard_floor(self) -> GuardFloorRepository: ...
    @property
    def guard_activity(self) -> GuardActivityRepository: ...
    async def effective_limits(self) -> Mapping[Limit, int]: ...


class GuardUnit(GuardCheckUnit, Protocol):
    """Yönetimin kiracı işlemi: denetim birimi + studio'nun dar okuması + denetim kaydı (platform). Bileşim sağlar
    (portal-api / ops-api `PgTenantScope`)."""
    @property
    def guard_references(self) -> GuardProfileReferences: ...
    @property
    def audit(self) -> AuditLog: ...
    @property
    def idempotency(self) -> Idempotency: ...


GuardScope = Callable[[UUID], AbstractAsyncContextManager[GuardUnit]]
GuardCheckScope = Callable[[UUID], AbstractAsyncContextManager[GuardCheckUnit]]


@dataclass(frozen=True)
class StreamState:
    """Akışlı cevabın denetim durumu (çağrı başına): yargılanmış önek uzunluğu ve önekin özeti (seçenek dizini
    başına). Metin yok. Gelen metin aynı önekle başlamıyorsa durum geçersizdir."""
    judged: Mapping[int, int]
    digests: Mapping[int, str]


class StreamStates(Protocol):
    """Akış durumu deposu (Redis, `guard:stream:<kurum>:<anahtar özeti>:<litellm_call_id>`, 10 dk ömür). Çağrı
    kimliğini istemci belirleyebilir (`x-litellm-call-id`): anahtar kurum ve anahtar özetiyle kapsanır."""
    async def get(self, call_id: str) -> StreamState | None: ...
    async def put(self, call_id: str, state: StreamState) -> None: ...
    async def first_seen(self, call_id: str, keys: Sequence[tuple[str, str, str]]) -> frozenset[tuple[str, str, str]]:
        """Sayılmış (tür, etiket, sonuç) kümesine atomik ekleme (Redis `SADD`): yalnızca ilk kez eklenenler döner —
        eşzamanlı iki tur aynı bulguyu iki kez saymaz."""
        ...


class RedirectMemory(Protocol):
    """Verilmiş yönlendirme kararı (KYR, ADR-104 Ek 6 madde 3; Redis `guard:redirect:<anahtar>`, 10 dk ömür). Anahtarı
    çağıran kurar (kurum, profil, sistem iletisi özeti, son kullanıcı metni özeti); değer yalnızca konu kimlikleri."""
    async def recall(self, key: str) -> tuple[str, ...]: ...
    async def remember(self, key: str, topic_ids: Sequence[str]) -> None: ...
    async def forget(self, key: str) -> None: ...


class JudgeKeyMarks(Protocol):
    """guard'ın aldığı yargıç anahtarlarının SHA-256 özetleri (KYR yargıç güvencesi; Redis `guard:judgekey:<özet>`,
    anahtar ömrü kadar). LiteLLM `user_api_key_hash` aynı özettir; anahtarın kendisi saklanmaz."""
    async def mark(self, key_hash: str) -> None: ...
    async def marked(self, key_hash: str) -> bool: ...


class JudgeUnavailableError(Exception):
    """Yargıç kararı alınamadı (K3: istek geçer, `unchecked`). `reason`: unavailable | timeout | budget | denied."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class Judge(Protocol):
    """Anlamsal yargıç (LLM yargıç bağdaştırıcısı, adım 6). Metin loglanmaz."""
    async def judge(self, tenant_id: UUID, side: Side, text: str, context: str, categories: frozenset[Category],
                    topics: tuple[Topic, ...]) -> Judgement:
        """Erişilemez / zaman aşımı / bütçe → `JudgeUnavailableError`."""
        ...


class RateLimiter(Protocol):
    """Sabit pencereli hız sınırı (Redis, `guard:rl:*`): dış koruma API'sinde kurumun dakikalık denetimi."""
    async def hit(self, bucket: str, limit: int, window_s: int, cost: int = 1) -> bool:
        """Sayacı `cost` kadar artırır (tek komut); sınır içindeyse True."""
        ...


class JudgeHealth(Protocol):
    """Yargıcın platform geneli son hatası (Redis `guard:judge:last_error`; yalnızca zaman ve neden, K3 uyarısı).
    Yalnızca alarm nedenleri (`unavailable`, `timeout`) yazılır: bütçe ve izin kurumun kendi durumudur."""
    async def failed(self, reason: str) -> None: ...
    async def last(self) -> JudgeError | None: ...
