"""harness sözleşmesi — portalın harness tablolarına erişimi (H20 adım 10, §15.3): koşu istatistikleri ve izi, üretilen
dosya, webhook ayarları. SQL harness'in adaptörlerinde. Kiracı işlemine bağlı (oturum + kiracı): portalın denetim,
onay ve değerlendirme sözleşmeleriyle aynı desen; portal kiracı işlemine `HarnessTablesFor` ile bağlanır.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Protocol
from uuid import UUID

from modules.harness.contract.values import SAFE_TYPES, DeliveryStatus, RunDetailState, WebhookStatus


@dataclass(frozen=True)
class GeneratedFile:
    """Sandbox'ta üretilen dosya (ADR-042): yalnızca üreten kullanıcı (ya da kurum yöneticisi) indirir."""
    id: UUID
    user_subject: str
    assistant_slug: str
    name: str
    size: int
    content_type: str
    object_key: str
    created_at: datetime
    expires_at: datetime

    @property
    def served_type(self) -> str:
        return self.content_type if self.content_type in SAFE_TYPES else "application/octet-stream"


@dataclass(frozen=True)
class Webhook:
    id: UUID
    url: str
    events: tuple[str, ...]
    status: WebhookStatus
    failures: int
    last_status: str | None
    last_error: str | None
    last_at: datetime | None
    created_at: datetime


@dataclass(frozen=True)
class Delivery:
    id: UUID
    event: str
    status: DeliveryStatus
    attempts: int
    last_error: str | None
    created_at: datetime
    delivered_at: datetime | None


@dataclass(frozen=True)
class GateLoad:
    """Kurumun ajan kapısının anlık yükü (ADR-087): çalışan kök koşu ve sırada bekleyen; içerik yok."""
    active: int
    waiting: int


class GateProbe(Protocol):
    """Operatör kokpiti: kurumların kapı yükü (salt okuma)."""

    async def load(self, tenant_ids: list[UUID]) -> dict[UUID, GateLoad]: ...


@dataclass(frozen=True)
class RunDetail:
    """Koşunun maskelenmiş ayrıntısı (KAY, ADR-112; `run_details`). `state` `written` değilse `steps` boştur.

    `steps` düz listedir; adım, özetteki (`timeline`) olayla ve onun iç adımlarıyla `id` üzerinden eşleşir, sırayla
    değil. İçeriği yazılmayan adım listede yoktur. Her adım: `{id, inputs?, titles?, files?, output?, message?}`:
    - `inputs`: `[{name, text, state}]`; `name` alan yolu (`filter.user`), gösterilemeyen parça `[alan]`; parola gibi
      alanların `text`'i `[gizlendi]`;
    - `titles` (bulunan doküman ve başlık), `files` (üretilen dosya): `[{text, state}]`;
    - `output` (sonuç), `message` (hata iletisi): `{text, state}`.
    `state`: `full` bütün, `cut` kısaltıldı, `dropped` güvenle kısaltılamadı (`text` boş).
    `truncated`: koşunun toplam sınırına sığmayan metinler hiç yazılmadı (önce sonuçlar düşer)."""
    state: RunDetailState
    steps: list[dict[str, Any]]
    truncated: bool = False
    created_at: datetime | None = None


class RunStats(Protocol):
    """Asistan koşu özetleri ve koşu izi (ADR-031, ADR-050; `runs`): içeriksiz, yalnızca okuma. Tarih aralıklı
    yöntemlerde gün kurumun günüdür (`timezone`, IANA; zorunlu, BK D3): aralık sınırı ve günlük gruplama o dilimde."""

    async def per_assistant(self, start: date, end: date, slug: str | None = None, *,
                            timezone: str) -> list[dict[str, Any]]: ...

    async def daily(self, start: date, end: date, slug: str | None = None, *,
                    timezone: str) -> list[dict[str, Any]]: ...

    async def activity(self, start: date, end: date, timezone: str, slug: str | None = None) -> list[dict[str, Any]]:
        """Haftanın günü × saat, kurumun saat diliminde (`timezone`, IANA; DZ3 A5; aralık da o dilimde, BK D3): dow
        1–7, hour 0–23, runs."""
        ...

    async def channels_daily(self, start: date, end: date, slug: str | None = None, *,
                             timezone: str) -> list[dict[str, Any]]:
        """Gün × kanal: day, channel, runs."""
        ...

    async def errors_by_category(self, start: date, end: date, slug: str | None = None, *,
                                 timezone: str) -> list[dict[str, Any]]: ...

    async def guard_blocks(self, start: date, end: date, slug: str | None = None, *,
                           timezone: str) -> list[dict[str, Any]]: ...

    async def reliability(self, start: date, end: date, slug: str | None = None, *,
                          timezone: str) -> list[dict[str, Any]]: ...

    async def connections(self, start: date, end: date, slug: str | None = None, *,
                          timezone: str) -> list[dict[str, Any]]: ...

    async def recent_errors(self, start: date, end: date, limit: int, slug: str | None = None, *,
                            timezone: str) -> list[dict[str, Any]]: ...

    async def list_runs(self, start: date, end: date, slug: str | None, channel: str | None, finish: str | None,
                        limit: int, before: datetime | None = None, *,
                        timezone: str) -> list[dict[str, Any]]: ...

    async def get_run(self, run_id: UUID) -> dict[str, Any] | None:
        """Koşunun satırı ve zaman çizelgesi; `user_subject` başlatan, `approvers` işlem kimliği → karar veren."""
        ...

    async def get_run_detail(self, run_id: UUID, retention_days: int) -> RunDetail | None:
        """Koşunun ayrıntısı ya da neden olmadığı (`state`); koşu yoksa ya da başka kurumunsa None. İzin ve denetim
        satırı çağıranın. `retention_days`: kurumun `run_detail_retention_days` değeri."""
        ...

    async def end_users(self, start: date, end: date, limit: int, *,
                        timezone: str) -> list[dict[str, Any]]:
        """Son kullanıcı kırılımı (API koşuları): end_user, runs, prompt_tokens, completion_tokens, errors, last_at."""
        ...

    async def users(self, start: date, end: date, limit: int, *,
                    timezone: str) -> list[dict[str, Any]]:
        """Portal üyesi (KK): user_subject, runs, prompt_tokens, completion_tokens, errors, assistants, last_at."""
        ...

    async def value(self, start: date, end: date, *, timezone: str) -> list[dict[str, Any]]:
        """Değer raporu (KK-C): assistant_slug, done, task_runs, people (değerlendirme / önizleme hariç)."""
        ...

    async def tokens_since(self, since: datetime, subject: str | None = None) -> dict[str, int]:
        """Kişi başına `since`'ten bu yana token (KK; `subject` verilirse yalnızca o kişi)."""
        ...


class ActionWriteCounts(Protocol):
    """Değer raporu (KK-C; `mcp_pending_actions`, `task_auto_writes`): kurumun bağlı sistemlere yazdığı işlemler."""

    async def write_counts(self, start: datetime, end: datetime) -> tuple[dict[str, tuple[int, int]], int]:
        """(asistan kısa adı → (çalıştırılan, reddedilen), görevin onaysız yazma toplamı)."""
        ...


class GeneratedFiles(Protocol):
    async def get(self, file_id: UUID) -> GeneratedFile | None: ...


class WebhookSettings(Protocol):
    """Kurumun webhook'ları ve teslim kaydı (göç 0041, ADR-048)."""

    async def list(self) -> list[Webhook]: ...

    async def get(self, webhook_id: UUID) -> Webhook | None: ...

    async def create(self, url: str, events: tuple[str, ...], secret: str, actor: str) -> UUID: ...

    async def delete(self, webhook_id: UUID) -> None: ...

    async def set_secret(self, webhook_id: UUID, secret: str) -> None: ...

    async def activate(self, webhook_id: UUID) -> None: ...

    async def add_delivery(self, webhook_id: UUID, event: str, payload: dict[str, Any]) -> UUID:
        """Ön koşul: webhook çağıranın kurumunda olmalı; değilse yazım reddedilir, hata türü tanımsız (göç 0041
        bileşik FK). Çağıran kimliği kendi kurumunun listesinden alır."""
        ...

    async def deliveries(self, webhook_id: UUID, limit: int) -> list[Delivery]: ...


class HarnessTables(Protocol):
    runs: RunStats
    generated_files: GeneratedFiles
    webhooks: WebhookSettings
    tasks: Any                     # TaskRepository (harness.ports; OT O1) — portalın kiracı işleminde
    workload: Any                  # studio'nun AssistantWorkload'u (AR)
    actions: Any                   # ActionApprovalRepository (harness.ports; KK-B dört göz)
    memory: Any                    # kullanıcı ve asistan belleği (harness; AM5)


# (açık transaction, kiracı) → HarnessTables
HarnessTablesFor = Callable[[Any, UUID], HarnessTables]
