"""İzin kataloğu (YT0, ADR-092; ANAYASA §7.18): her kurum işlevi bir izne bağlıdır.

Yetkinin kaynağı Keycloak'tır: her izin kurumun realm'inde `hisar-portal` istemci rolüdür, sistem rolleri (sahip,
yönetici, üye) ve kurumun kendi rolleri bileşik roldür (YT1). Bu dosya izinlerin **adlarını** ve sistem rollerinin
**varsayılan içeriğini** tutar; Keycloak realm şablonu buradan üretilir, uygulama izni `Principal.require(...)` ile
denetler. Kısıt kataloğu (`hisar_core/limits/catalog.py`) gibi tek dosya: izin uydurulmaz, CI her izinde açıklama ve
varsayılan rol arar. Geçişte (YT1 öncesi) izin kümesi kullanıcının veritabanındaki rolünden bu tabloyla türetilir —
davranış bugünküyle birebir aynıdır.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Perm(StrEnum):
    # platform
    USERS_MANAGE = "platform.users.manage"
    USERS_OWNER = "platform.users.owner"
    API_KEYS_MANAGE = "platform.api_keys.manage"
    APPROVALS_REVIEW = "platform.approvals.review"
    GUARDRAILS_MANAGE = "platform.guardrails.manage"
    SSO_VIEW = "platform.sso.view"
    SSO_MANAGE = "platform.sso.manage"
    SSO_GROUPS = "platform.sso.groups"
    # kurum içeriği (grup kısıtlı asistan / koleksiyon / bağlantı görünürlüğü)
    CONTENT_VIEW_ALL = "content.view_all"
    # studio
    ASSISTANTS_MANAGE = "studio.assistants.manage"
    ASSISTANTS_PUBLISH = "studio.assistants.publish"
    ASSISTANTS_DELETE = "studio.assistants.delete"
    SKILLS_MANAGE = "studio.skills.manage"
    # knowledge
    COLLECTIONS_MANAGE = "knowledge.collections.manage"
    # connections
    CONNECTIONS_MANAGE = "connections.manage"
    TOOL_RULES_MANAGE = "connections.rules.manage"
    # conversations
    CHAT_DRAFT = "conversations.chat.draft"
    FEEDBACK_REVIEW = "conversations.feedback.review"
    INSIGHTS_VIEW = "conversations.insights.view"
    INSIGHTS_MANAGE = "conversations.insights.manage"
    # evaluation
    EVALUATION_MANAGE = "evaluation.manage"
    # harness
    TASKS_MANAGE_ALL = "harness.tasks.manage_all"
    TASK_AUTONOMY = "harness.tasks.autonomy"
    TASK_FULL_AUTONOMY = "harness.tasks.full_autonomy"
    TASK_LIMITS = "harness.tasks.limits"
    ACTION_RULES_MANAGE = "harness.actions.manage"
    WEBHOOKS_MANAGE = "harness.webhooks.manage"
    MEMORY_SHARED = "harness.memory.shared"
    FILES_VIEW_ALL = "harness.files.view_all"
    # analitik (görünümler)
    ANALYTICS_VIEW = "analytics.view"
    VALUE_MANAGE = "analytics.value.manage"
    # voice
    VOICE_CALLS_VIEW = "voice.calls.view"
    VOICE_LEXICON_MANAGE = "voice.lexicon.manage"
    VOICE_LIBRARY_MANAGE = "voice.library.manage"
    VOICE_BATCHES_VIEW_ALL = "voice.batches.view_all"
    # marketplace, sandbox
    MARKETPLACE_MANAGE = "marketplace.manage"
    SANDBOX_DOMAINS_MANAGE = "sandbox.domains.manage"


@dataclass(frozen=True)
class PermInfo:
    description: str
    roles: tuple[str, ...]          # varsayılan sistem rolleri (owner | admin | member)


_A = ("owner", "admin")
_O = ("owner",)
CATALOG: dict[Perm, PermInfo] = {
    Perm.USERS_MANAGE: PermInfo("Kullanıcı davet et, rol ver, kaldır", _A),
    Perm.USERS_OWNER: PermInfo("Sahip rolünü ver ya da al", _O),
    Perm.API_KEYS_MANAGE: PermInfo("Kurum API anahtarı oluştur, sil", _A),
    Perm.APPROVALS_REVIEW: PermInfo("Onay isteklerini gör, onayla, reddet; dört göz bildirimleri", _A),
    Perm.GUARDRAILS_MANAGE: PermInfo("Koruma kurallarını düzenle", _A),
    Perm.SSO_VIEW: PermInfo("SSO ayarını gör", _A),
    Perm.SSO_MANAGE: PermInfo("SSO kur, alan adı doğrula, aç / kapat", _O),
    Perm.SSO_GROUPS: PermInfo("SSO grup eşlemesini düzenle", _A),
    Perm.CONTENT_VIEW_ALL: PermInfo("Grup kısıtlı asistan, koleksiyon ve bağlantıları da gör ve kullan", _A),
    Perm.ASSISTANTS_MANAGE: PermInfo("Asistan oluştur, düzenle, erişim, görünüm, arşiv, ayarlar", _A),
    Perm.ASSISTANTS_PUBLISH: PermInfo("Asistan yayınla, sürüme dön, dışa aktar", _A),
    Perm.ASSISTANTS_DELETE: PermInfo("Arşivdeki asistanı kalıcı sil", _O),
    Perm.SKILLS_MANAGE: PermInfo("Kurum skill'lerini yönet", _A),
    Perm.COLLECTIONS_MANAGE: PermInfo("Koleksiyon oluştur, düzenle, sil; doküman yükle, sil", _A),
    Perm.CONNECTIONS_MANAGE: PermInfo("MCP ve REST API bağlantılarını yönet", _A),
    Perm.TOOL_RULES_MANAGE: PermInfo("Kurum araç kurallarını yönet", _A),
    Perm.CHAT_DRAFT: PermInfo("Taslak asistanla sohbet et (önizleme)", _A),
    Perm.FEEDBACK_REVIEW: PermInfo("Geri bildirimden öneri al, uygula", _A),
    Perm.INSIGHTS_VIEW: PermInfo("Soru içgörülerini gör", _A),
    Perm.INSIGHTS_MANAGE: PermInfo("Soru içgörüsü ayarını değiştir", _O),
    Perm.EVALUATION_MANAGE: PermInfo("Değerlendirme seti ve koşuları yönet", _A),
    Perm.TASKS_MANAGE_ALL: PermInfo("Bütün görevleri gör, durdur; başkasının görevine tetik kur", _A),
    Perm.TASK_AUTONOMY: PermInfo("Görev kademesini değiştir", _A),
    Perm.TASK_FULL_AUTONOMY: PermInfo("Görevi tam özerk kademeye al", _O),
    Perm.TASK_LIMITS: PermInfo("Görev ayarlarını (eşikler) değiştir", _O),
    Perm.ACTION_RULES_MANAGE: PermInfo("İşlem onay kurallarını değiştir", _A),
    Perm.WEBHOOKS_MANAGE: PermInfo("Çalıştırma bildirimi adreslerini yönet", _A),
    Perm.MEMORY_SHARED: PermInfo("Asistanın paylaşılan belleğini gör ve düzenle", _A),
    Perm.FILES_VIEW_ALL: PermInfo("Başkasının ürettiği dosyaları gör", _A),
    Perm.ANALYTICS_VIEW: PermInfo("Analitik, kullanım, sağlık ve koşu izini gör", _A),
    Perm.VALUE_MANAGE: PermInfo("Değer raporunun dakika değerlerini düzenle", _A),
    Perm.VOICE_CALLS_VIEW: PermInfo("Sesli görüşmeleri ve analizlerini gör", _A),
    Perm.VOICE_LEXICON_MANAGE: PermInfo("Kurum telaffuz sözlüğünü yönet", _A),
    Perm.VOICE_LIBRARY_MANAGE: PermInfo("Kurum seslerini yönet", _A),
    Perm.VOICE_BATCHES_VIEW_ALL: PermInfo("Başkasının toplu ses işini gör", _A),
    Perm.MARKETPLACE_MANAGE: PermInfo("Pazaryerinden ajan kur, kaldır, yapılandır", _A),
    Perm.SANDBOX_DOMAINS_MANAGE: PermInfo("Sandbox internet izinlerini yönet", _A),
}
SYSTEM_ROLES = ("owner", "admin", "member")


def permissions_for_role(role: str | None) -> frozenset[str]:
    """Sistem rolünün varsayılan izinleri (geçiş: veritabanındaki rolden; YT1'de belirteçten gelir)."""
    if not role:
        return frozenset()
    return frozenset(p.value for p, info in CATALOG.items() if role in info.roles)


def role_can(role: object, permission: Perm) -> bool:
    """Kayıtlı kullanıcının (oturumu olmayan: görev sahibi, bildirim alıcısı) sistem rolü bu izni veriyor mu. YT1'de
    kullanıcının Keycloak rollerinden okunur."""
    value = getattr(role, "value", role)
    return permission.value in permissions_for_role(str(value) if value else None)


ALL = frozenset(p.value for p in Perm)
