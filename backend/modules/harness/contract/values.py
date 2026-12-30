"""harness sözleşmesinin değer kümeleri (DZ4 adım 5): kanal, çalıştırma durumu, koşu sonucu, webhook ve teslim durumu;
yapılandırma alanı türleri, ajan sıralaması ve güvenli dosya türleri. `modules.harness.contract` buradan dışa verir."""
from __future__ import annotations

from enum import StrEnum


# Kanal (kurum kuralı, yazma politikası, koşu kaydı, analitik), çalıştırmanın dış durumu (ADR-046; görev geçmişi de),
# koşu sonucu (ADR-031; cancelled: kullanıcı durdurdu), webhook ve teslim
class Channel(StrEnum):
    PORTAL, API, EMBED, EVAL, PREVIEW, TASK, VOICE = "portal", "api", "embed", "eval", "preview", "task", "voice"


class AgentRunStatus(StrEnum):
    QUEUED, RUNNING, REQUIRES_ACTION = "queued", "running", "requires_action"
    COMPLETED, FAILED, CANCELLED = "completed", "failed", "cancelled"


class RunOutcome(StrEnum):
    ANSWERED, NOT_FOUND, ERROR, CANCELLED = "answered", "not_found", "error", "cancelled"


# Koşu ayrıntısının ekrandaki durumu (KAY, ADR-112): yazıldı; koşu yeni bitti, maskeleniyor; yazılamadı; koşu başlarken
# kayıt kapalıydı; saklama süresi doldu; bu kanalda tutulmaz
class RunDetailState(StrEnum):
    WRITTEN, PENDING, FAILED = "written", "pending", "failed"
    OFF, EXPIRED, OUT_OF_SCOPE = "off", "expired", "out_of_scope"


RUN_DETAIL_CHANNELS = frozenset({Channel.PORTAL, Channel.TASK})


class WebhookStatus(StrEnum):
    ACTIVE, SUSPENDED = "active", "suspended"       # suspended: art arda başarısız teslimden sonra


class DeliveryStatus(StrEnum):
    PENDING, DELIVERED, FAILED = "pending", "delivered", "failed"


# Yapılandırma alanı türleri: düz değerler ve kiracının kayıtlarıyla doğrulananlar (koleksiyon kimliği, onaylı
# bağlantı adı). Yeni tür eklemek: buraya ad + harness'teki doğrulayıcı kayıt defterine bir satır.
FIELD_TYPES = ("text", "number", "boolean", "select", "collection", "connection")

AGENT_SORTS = ("name", "created_at", "updated_at")

# Tarayıcıda çalıştırılabilir / betik taşıyabilen türler (html, svg, js…) asla kendi türüyle dönmez
SAFE_TYPES = frozenset({
    "application/pdf", "text/csv", "text/plain", "application/json", "image/png", "image/jpeg",
    "application/zip",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
})
