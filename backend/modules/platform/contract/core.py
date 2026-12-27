"""platform sözleşmesi (ANAYASA §2, B2; HS): diğer modüllerin platforma dayandığı TEK yüzey.

Kiracı kısıtları, kiracı bağlantısı (durum, LiteLLM takımı), kiracı listesi, denetim kaydı, idempotency, kısa ömürlü
çağrı anahtarı, genel onay (dört göz) ve bildirim işi. Denetim kaydı
çağıranın açık transaction'ında yazılır (işlem geri alınırsa kayıt da yoktur); modüller `audit_log`'a doğrudan yazmaz.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from hisar_core.digest import canonical_digest
from hisar_core.errors import AppError
from hisar_core.jobs import Job, Jobs
from hisar_core.json_values import is_array
from hisar_core.limits import Limit
from hisar_core.org_token import OrgToken
from hisar_core.processes import PORTAL_APP
from hisar_core.ratelimit import PER_MINUTE, RateBucket
from hisar_core.resource_access import effective_groups


class TenantLimits(Protocol):
    async def get(self, tenant_id: UUID, limit: Limit) -> int:
        """Kiracının etkin kısıt değeri (kiracı değeri ?? platform varsayılanı)."""
        ...

    async def effective(self, tenant_id: UUID) -> Mapping[Limit, int]: ...


class TenantTimezones(Protocol):
    """Kurumun saat dilimi, kurum işlemi dışından (DZ3 A5): ajan koşusu (bugün, aylık bütçe), toplu işin gece
    penceresi. İşlem içinde aynı değer `TenantAccount.timezone()`."""

    async def timezone(self, tenant_id: UUID) -> str:
        """IANA adı; kurum ayarlamamışsa kurulum varsayılanı."""
        ...


class TenantGuard(Protocol):
    async def binding(self, tenant_id: UUID) -> tuple[str, str | None] | None:
        """(durum, litellm_team_id) ya da kiracı yoksa None."""
        ...

    async def tenant_of_team(self, team_id: str) -> UUID | None:
        """Ters arama (KS): LiteLLM takımı → kurum (etkin, kurulumda ya da askıda); tanınmayan takım None. Takım
        geçidin doğruladığı anahtardan gelir (Generic Guardrail API); çağıran önbellekler (her çağrı bütün kurumlar)."""
        ...


@dataclass(frozen=True)
class ApiKeyIdentity:
    """Doğrulanmış müşteri anahtarı (ADR-009): LiteLLM'de geçerli, takımı iddia ettiği kiracının takımı (Z9), kiracı
    etkin. `metadata` anahtarın LiteLLM meta verisi (yalnızca master key yazar; amaç, gruplar — çağıran yorumlar)."""
    key: str
    tenant_id: UUID
    team_id: str
    alias: str | None
    metadata: Mapping[str, Any]
    budget_exhausted: bool = False     # anahtarın kendi bütçesi doldu (LiteLLM'siz yollar önceden bakar, ADR-089 ek 4)

    @property
    def user_groups(self) -> tuple[str, ...]:
        """Anahtarın kullanıcı grupları (ACL): `metadata.user_groups` yalnızca master key'le yazılır (portal sohbet,
        görev, gömme, "Arama dene" anahtarı); biçim denetlenir, en çok KEY_GROUPS_MAX, üst yollarıyla açılır (YT3 K4:
        harness çağıranı ve arama süzgeci etkin gruplarla). Grubu olmayan anahtar: boş (yalnızca herkese açık
        belgeler). Kurum ve gruplar iç uçlarda istek gövdesinden değil buradan okunur (SG F0)."""
        raw = self.metadata.get("user_groups")
        if not is_array(raw):
            return ()
        return effective_groups(g for g in raw[:KEY_GROUPS_MAX] if isinstance(g, str) and is_group_path(g))

    @property
    def permissions(self) -> frozenset[str]:
        """Kişinin etkin izinleri: kurum belirtecinden (`bound_to`) ya da portalın kendi kimliğinden (ses kütüphanesinin
        kullanır kuralı, YT3 K9). Anahtar meta verisi izin taşımaz (master key yazmaz); yoksa boş."""
        raw = self.metadata.get("permissions")
        return frozenset(p for p in raw if isinstance(p, str)) if is_array(raw) else frozenset()

    @property
    def needs_org_token(self) -> bool:
        """Etkileşimli portal anahtarı: kişi ve gruplar Keycloak'ın kurum belirtecinden (SG F2)."""
        return self.metadata.get("purpose") == "portal-chat"

    def bound_to(self, token: OrgToken) -> ApiKeyIdentity:
        """Doğrulanmış kurum belirteciyle: kurum aynı olmalı; kişi, gruplar, izinler ve yönetici belirteçten
        (anahtardaki iddia yok sayılır, yöneticinin genişletilmiş grupları dışında)."""
        if token.tenant_id != self.tenant_id:
            raise AppError("invalid_org_token", 401, "Kurum belirteci geçersiz")
        return replace(self, metadata={**self.metadata, "user": token.subject, "manager": token.manager,
                                       "user_groups": list(token.groups_with(self.user_groups)),
                                       "permissions": sorted(token.permissions)})


class ApiKeys(Protocol):
    async def authenticate(self, key: str) -> ApiKeyIdentity:
        """Hata: invalid_api_key (401), key_not_bound_to_tenant (403), tenant_not_active (403),
        gateway_unavailable (502)."""
        ...


class TenantDirectory(Protocol):
    async def tenant_ids(self) -> list[UUID]:
        """Verisi olabilecek kiracılar (yalnızca kimlik; tarama her kiracının kendi RLS bağlamında)."""
        ...


class AuditLog(Protocol):
    """Yalnızca ekler; içerik yazılmaz (ANAYASA §7.7), ayrıntıda kimlik ve sayı."""

    async def append(self, action: str, resource: str | None = None, detail: dict[str, Any] | None = None,
                     actor_type: str = "system", user_id: UUID | None = None) -> None: ...


class Idempotency(Protocol):
    """`Idempotency-Key` (ANAYASA §5; docs/02 › Idempotency): önce ayır, işi yap, sonra yanıtı yaz. Yanıtta gizli
    değer ve müşteri içeriği yok. Kayıt 24 saat; çağıranın açık transaction'ında."""

    async def reserve(self, scope: str, key: str, request_hash: str) -> dict[str, Any] | None:
        """Yeni ise None (ayrıldı). Tamamlanmışsa saklı yanıt. Gövde farklıysa
        AppError(idempotency_key_reused); ilk istek sürüyorsa AppError(idempotency_in_progress)."""
        ...

    async def complete(self, scope: str, key: str, response: dict[str, Any]) -> None: ...

    async def release(self, scope: str, key: str) -> None: ...

    async def purge_expired(self) -> int:
        """Süresi dolmuş anahtarları siler; silinen sayısı."""
        ...


CALL_KEY_TTL_S = 3600            # kısa ömürlü çağrı anahtarının LiteLLM'deki ömrü
# Kurumun dakikalık asistan çağrısı kovası (çağrı anahtarı ve gömme oturumu paylaşır)
AGENT_CALLS_BUCKET = RateBucket("agent", PER_MINUTE, "agent_calls_per_minute")
CALL_KEY_CACHE_S = 3300          # önbellekte bundan önce düşer: süresi dolmak üzere anahtar kullanılmaz
BATCH_KEY_TTL_S = 86400          # SES S5: toplu iş anahtarı (gece penceresine ve işlemeye yeter); kuyrukta şifreli


class CallKeys(Protocol):
    """Kurumun kısa ömürlü çağrı anahtarı ve dakikalık asistan sınırı (H20 adım 9): portal sohbeti ve
    değerlendirme asistanı ve modeli kurumun anahtarıyla çağırır (harcama kurum takımına, ADR-009). Anahtar
    (kullanıcı, grup kümesi) başına; gruplar anahtarın metadata'sında (koleksiyon erişimi)."""

    async def admit(self, tenant_id: UUID, per_minute: int) -> None:
        """Dakikalık sınır (`agent_calls_per_minute`): doluysa AppError(rate_limited, 429)."""
        ...

    async def key(self, tenant_id: UUID, team: str, slug: str, subject: str, groups: tuple[str, ...],
                  *, manager: bool = False) -> str:
        """Geçerli anahtar (önbellekten ya da yeni); yenisi üretilince öncekinin LiteLLM kaydı silinir."""
        ...

    async def task_key(self, tenant_id: UUID, team: str, slug: str, subject: str, groups: tuple[str, ...],
                       *, manager: bool, task_id: UUID, level: int = 0, tpm: int = 0, max_spend_cents: int = 0) -> str:
        """Otonom görev anahtarı (OT O1): sahibinin kimliğiyle, görev kimlikli ve kademeli, önbelleksiz. `tpm` /
        `max_spend_cents` (OT O4): LiteLLM'in anahtar sınırları (`tpm_limit`, `max_budget`); 0 = yok."""
        ...

    async def fresh_key(self, tenant_id: UUID, team: str, slug: str, subject: str, groups: tuple[str, ...],
                        *, manager: bool = False) -> str:
        """Önbelleğe girmeyen, tam ömürlü (`CALL_KEY_TTL_S`) çağrı anahtarı (SES S6 sesli görüşme: görüşme boyunca
        geçerli kalsın; önbellekteki anahtarın ömrünün sonu olabilir)."""
        ...

    async def batch_key(self, tenant_id: UUID, team: str, slug: str, subject: str) -> str:
        """Toplu ses işi (SES S5): kişinin kimliğiyle, grupsuz, önbelleğe girmeyen, `BATCH_KEY_TTL_S` ömürlü anahtar
        (iş kuyrukta şifreli saklanır; harcama kurum takımına, kişiyle)."""
        ...

    async def phone_key(self, tenant_id: UUID, team: str, slug: str, assistant_slug: str, number_id: UUID) -> str:
        """Telefon görüşmesi (TEL K1, ADR-106): kişisiz, amaç `voice-phone`, yalnızca `assistant_slug` asistanına bağlı
        (üst veri `phone.assistant`), kimlik `phone:<number_id>`, grupsuz ve yöneticisiz; önbelleğe girmeyen,
        `CALL_KEY_TTL_S` ömürlü yeni anahtar (harcama kurum takımına)."""
        ...

    async def judge_key(self, tenant_id: UUID, team: str, model: str) -> str:
        """Kurumun yargıç anahtarı (KS K1, guard-service): tek model, korumadan çıkmış; (kurum, model) önbellekli."""
        ...

    async def renew(self, tenant_id: UUID, subject: str, groups: tuple[str, ...], *, manager: bool = False) -> None:
        """Anahtar LiteLLM'de düşmüş (`invalid_api_key`): önbellek boşalır, sonraki `key` yenisini üretir."""
        ...


# (açık transaction, kiracı) → Idempotency
IdempotencyFor = Callable[[Any, UUID], Idempotency]


# (açık transaction, kiracı) → AuditLog. Transaction çağıranın veritabanı oturumudur (tür sözleşmede açık değil:
# sözleşme çerçeve bilmez); kayıt işlemle birlikte yazılır ya da geri alınır.
AuditLogFor = Callable[[Any, UUID], AuditLog]


# --- Genel onay sözleşmesi (dört göz, ADR-052; HS adım 2) --------------------------------------------------------
# Kurum bir bayrağı açtığında işlem uygulanmaz, istek olur; başka bir owner/admin onaylayınca istekteki dondurulmuş
# hâlle uygulanır (uygulayıcı işlemin sahibi modüldedir, bağlamada türüne göre kaydedilir). Onayda hedef değiştiyse
# (parmak izi) istek geçersiz olur. Onaylayan isteyenden farklı olmalı.

KINDS = ("assistant_publish", "assistant_promote", "mcp_write_tools", "skill_publish", "tool_rules", "publish_rules")
STATUSES = ("pending", "approved", "rejected", "stale", "withdrawn", "expired")
TTL_DAYS = 7
SUMMARY_MAX = 40
FOUR_EYES_MIN_REVIEWERS = 2      # isteyen kendini onaylayamaz: onay yetkili en az iki kişi (four_eyes_needs_two_admins)
VALUE_MAX = 300


@dataclass(frozen=True)
class ApprovalRules:
    """Kurumun dört göz bayrakları: açıksa ilgili işlem istek olur."""
    publish: bool = False            # asistan yayını / üretime alma
    write: bool = False              # onaylı yazmayı açma / genişletme
    skills: bool = False             # kurum skill'i yayını
    rules: bool = False              # kurum araç kuralları
    changed_by: str | None = None
    changed_at: datetime | None = None

    @property
    def any(self) -> bool:
        return self.publish or self.write or self.skills or self.rules

    def flags(self) -> dict[str, bool]:
        return {"publish": self.publish, "write": self.write, "skills": self.skills, "rules": self.rules}


class ChangeKind(StrEnum):
    """Dört göz isteğinin türü (ADR-052; `change_requests.kind`): uygulayan, türün sahibi modülün applier'ı."""
    ASSISTANT_PUBLISH = "assistant_publish"
    ASSISTANT_PROMOTE = "assistant_promote"
    MCP_WRITE_TOOLS = "mcp_write_tools"
    SKILL_PUBLISH = "skill_publish"
    TOOL_RULES = "tool_rules"
    PUBLISH_RULES = "publish_rules"
    TASK_AUTONOMY = "task_autonomy"
    AGENT_ACTION = "agent_action"
    RESOURCE_DELETE = "resource_delete"


class ChangeStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    STALE = "stale"             # hedef istekten sonra değişti
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"


@dataclass(frozen=True)
class ChangeRequest:
    id: UUID
    kind: ChangeKind
    target_ref: str             # hedefin kimliği (asistan, bağlantı, skill kısa adı…); değer kümesi değil
    target_label: str
    payload: dict[str, Any]     # dondurulmuş içerik (JSON); biçimi isteğin türüne göre sahibi modülde
    fingerprint: str
    summary: list[dict[str, str]]       # özet satırları: field, before, after (`change`)
    note: str | None
    requested_by: str
    requester_email: str | None
    status: ChangeStatus
    decided_by: str | None
    decision_note: str | None
    created_at: datetime
    decided_at: datetime | None
    expires_at: datetime


@dataclass(frozen=True)
class Proposal:
    """İşlemin sahibi modülün hazırladığı istek: hedef, dondurulmuş içerik, parmak izi, özet."""
    kind: ChangeKind
    target_ref: str
    target_label: str
    payload: dict[str, Any]
    fingerprint: str
    summary: list[dict[str, str]] = field(default_factory=list[dict[str, str]])
    note: str | None = None


class PendingApprovalError(Exception):
    """Bayrak açık: işlem uygulanmadı, istek kaydedildi. API 202 + istek döner; diğer yöneticilerin e-postası istekle
    aynı transaction'da kuyrukta."""

    def __init__(self, request: ChangeRequest) -> None:
        super().__init__(request.kind)
        self.request = request


def digest(value: object) -> str:
    """Hedefin parmak izi: onay anında yeniden hesaplanır, değiştiyse istek geçersiz."""
    return canonical_digest(value, default=str)[:32]


def change(field_name: str, before: object, after: object) -> dict[str, str]:
    """Özet satırı (alan: önce → sonra), içerik kısaltılmış."""
    return {"field": field_name, "before": _short(before), "after": _short(after)}


def _short(value: object) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    return text if len(text) <= VALUE_MAX else text[:VALUE_MAX] + "…"


class Approvals(Protocol):
    """Tek kiracının açık transaction'ında onay işlemleri (portal'da `uow.approvals`)."""

    async def rules(self) -> ApprovalRules: ...

    async def save_rules(self, flags: Mapping[str, bool], actor: str) -> ApprovalRules:
        """Verilmeyen bayrak korunur. Hiçbiri açıkken bir bayrağı açmak kurumda en az iki owner/admin ister
        (`four_eyes_needs_two_admins`)."""
        ...

    async def propose(self, actor: str, proposal: Proposal) -> PendingApprovalError:
        """İstek kaydı + denetim + diğer yöneticilere e-posta işi; aynı hedefte bekleyen varsa
        `change_request_exists`."""
        ...

    async def get(self, request_id: UUID, *, lock: bool = False) -> ChangeRequest | None:
        """Süresi dolan bekleyen istek okurken `expired` olur. `lock`: satır işlem bitene kadar kilitli."""
        ...

    async def list(self, *, pending: bool) -> list[ChangeRequest]: ...

    async def admins(self) -> list[tuple[UUID, str, str]]:
        """Kurumun owner/admin'leri: (kullanıcı kimliği, subject, e-posta) — onaylayıcı seçimi ve denetimi."""
        ...

    async def decide(self, request_id: UUID, status: ChangeStatus, decided_by: str, note: str | None) -> ChangeRequest:
        """Bekleyen isteği sonuçlandırır + denetim; onay / retse isteyene e-posta işi. İstek artık beklemiyorsa
        `change_request_closed`: uygulayan servis bunu değişiklikle aynı işlemde çağırır, değişiklik de geri alınır."""
        ...


# (açık transaction, kiracı, iş kuyruğu, denetim kaydı) → Approvals; istek, denetim ve bildirim işi işlemle birlikte
ApprovalsFor = Callable[[Any, UUID, Jobs, AuditLog], Approvals]


# --- Bildirim işi (e-posta; platform.notify iş akışı, H17) -------------------------------------------------------
NOTIFY_APP = PORTAL_APP
NOTIFY_QUEUE, NOTIFY_WORKFLOW = "platform.notify", "platform.notify"
NOTIFY_CLASS = "platform.notify"            # DBOS sınıf adı (ADR-096)
WORKFLOW_CLASSES: Mapping[str, str] = {NOTIFY_WORKFLOW: NOTIFY_CLASS}


class Notice:
    """Bildirim türleri. İş yalnızca kimlik taşır; alıcı ve metin gönderimde çözülür (§2)."""
    TENANT_APPROVED = "tenant_approved"        # ref: kiracı, user: sahip
    SIGNUP_RECEIVED = "signup_received"        # ref: kiracı (başvuru), alıcı: operatör adresi
    CHANGE_REQUESTED = "change_requested"      # ref: değişiklik isteği, user: diğer yönetici
    CHANGE_DECIDED = "change_decided"          # ref: değişiklik isteği, alıcı: isteyen
    RESTORE_NOTICE = "restore_notice"          # ref: asistan:sürüm, user: diğer yönetici
    TASK_PAUSED = "task_paused"                # ref: görev, user: görevin sahibi (OT O1)
    TASK_RUN = "task_run"                      # ref: görev:koşu:completed|failed|awaiting|lowered|budget:sahibi
    #                                            awaiting'de sonda işlem kimliği: aynı koşunun her onayı ayrı bildirim
    TASK_DIGEST = "task_digest"                # ref: hafta:onaysız yazma:başarısız:iniş, user: sahibi (OT O4)
    TASK_RESULT = "task_result"                # ref: görev:koşu:sahibi — cevap gönderimde okunur, maskelenir (TB3)


def notify_job(tenant_id: UUID, kind: str, ref: str, user_id: UUID | None = None) -> Job:
    """Alıcı başına bir iş: aynı bildirim aynı kişiye iki kez gitmez (deterministik kimlik)."""
    user = str(user_id) if user_id else ""
    return Job(NOTIFY_APP, NOTIFY_QUEUE, NOTIFY_WORKFLOW, f"notify:{kind}:{ref}:{user}", (tenant_id, kind, ref, user))


# --- Kullanıcı grupları (ADR-015): koleksiyon erişimi ve SSO eşlemesi de aynı kuralı kullanır -----------------
# Grup adı ağaçtaki yoludur (YT3 K4): segment başına bugünkü desen, en çok 8 segment (group_depth_max tavanı), tam yol
# en çok GROUP_PATH_MAX karakter, baştaki `/` yok (Keycloak tam yolundan atılır). Var olan düz gruplar kök gruptur.
GROUP_SEGMENT = r"[a-z0-9][a-z0-9_-]{0,40}"
GROUP_PATTERN = rf"^{GROUP_SEGMENT}(/{GROUP_SEGMENT}){{0,7}}$"
GROUP_PATH_MAX = 200
MAX_GROUPS = 20
# Anahtar üst verisindeki gruplar: kişinin grupları + yöneticinin genişlettiği koleksiyon grupları (açılmadan önce)
KEY_GROUPS_MAX = 200


def is_group_path(name: str) -> bool:
    return len(name) <= GROUP_PATH_MAX and re.fullmatch(GROUP_PATTERN, name) is not None


def normalize_groups(groups: list[str] | tuple[str, ...], max_count: int = MAX_GROUPS) -> tuple[str, ...]:
    """Biçim ve sayı: kaynağın kademe listesinde `resource_groups_max` (YT3 K11), kişinin gruplarında MAX_GROUPS."""
    unique = tuple(dict.fromkeys(groups))
    if len(unique) > max_count or not all(is_group_path(g) for g in unique):
        raise AppError("validation_error", 422,
                       f"Gruplar en fazla {max_count}; yol en fazla {GROUP_PATH_MAX} karakter, biçim {GROUP_PATTERN}")
    return unique


def decided_audit(actor: Any, request: Any) -> dict[str, str]:
    """Dört gözle uygulanan işlemin denetim kaydında isteyen ve onaylayan birlikte (ADR-052)."""
    return {"by": actor.subject, "requested_by": request.requested_by, "change_request": str(request.id)}
