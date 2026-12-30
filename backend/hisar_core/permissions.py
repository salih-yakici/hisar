"""İzin kataloğu (YT0, ADR-092; ANAYASA §7.18): her kurum işlevi bir izne bağlıdır.

Yetkinin kaynağı Keycloak'tır: her izin kurumun realm'inde `hisar-portal` istemci rolüdür, sistem rolleri (sahip,
yönetici, üye) ve kurumun kendi rolleri bileşik roldür (YT1). Bu dosya izinlerin **adlarını** ve sistem rollerinin
**varsayılan içeriğini** tutar; Keycloak realm şablonu buradan üretilir, uygulama izni `Principal.require(...)` ile
denetler. Kısıt kataloğu (`hisar_core/limits/catalog.py`) gibi tek dosya: izin uydurulmaz, CI her izinde açıklama ve
varsayılan rol arar.

Esneklik kuralı (TL 2026-11-18): yeni rol kod istemez — rol Keycloak'ta izin kümesidir (YT2: Ayarlar › Roller).
Kod yalnızca yeni işlevle değişir (buraya bir izin + erişim haritasına uç). Bunun için: ad `modül.kaynak.eylem`
(eylem `view` · `use` · `create` · `manage` …); kurum üyesinin işleri de izne bağlı (`*.use`, `*.view`), rolsüz
açık yalnızca kimlik uçları; yönetme okumayı kapsar (`IMPLIES`, kodda genişletilir — kurum rolü yalnızca
`manage`'i seçse de okuyabilir); kod rol adıyla karar vermez (CI). Sistem rolleri kurumca değiştirilmez şablondur
(`kc-sync-realms` katalogla eşitler; yeni izin onlara kendiliğinden geçer); farklı ihtiyaç için kurum kendi rolünü
açar.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum


class Perm(StrEnum):
    # platform
    USERS_VIEW = "platform.users.view"
    USERS_MANAGE = "platform.users.manage"
    USERS_OWNER = "platform.users.owner"
    ROLES_VIEW = "platform.roles.view"
    ROLES_MANAGE = "platform.roles.manage"
    GROUPS_MANAGE = "platform.groups.manage"
    API_KEYS_VIEW = "platform.api_keys.view"
    API_KEYS_MANAGE = "platform.api_keys.manage"
    APPROVALS_REVIEW = "platform.approvals.review"
    GUARDRAILS_VIEW = "platform.guardrails.view"
    GUARDRAILS_MANAGE = "platform.guardrails.manage"
    GUARDRAILS_FLOOR = "platform.guardrails.floor"
    CATALOG_VIEW = "platform.catalog.view"
    SSO_VIEW = "platform.sso.view"
    SSO_MANAGE = "platform.sso.manage"
    SSO_GROUPS = "platform.sso.groups"
    SETTINGS_MANAGE = "platform.settings.manage"
    # kurum içeriği (grup kısıtlı asistan / koleksiyon / bağlantı görünürlüğü)
    CONTENT_VIEW_ALL = "content.view_all"
    # studio
    ASSISTANTS_VIEW = "studio.assistants.view"
    ASSISTANTS_MANAGE = "studio.assistants.manage"
    ASSISTANTS_PUBLISH = "studio.assistants.publish"
    ASSISTANTS_DELETE = "studio.assistants.delete"
    SKILLS_VIEW = "studio.skills.view"
    SKILLS_MANAGE = "studio.skills.manage"
    # knowledge
    COLLECTIONS_VIEW = "knowledge.collections.view"
    COLLECTIONS_MANAGE = "knowledge.collections.manage"
    COLLECTIONS_DELETE = "knowledge.collections.delete"
    # connections
    CONNECTIONS_LINK = "connections.links.own"
    CONNECTIONS_VIEW = "connections.view"
    CONNECTIONS_MANAGE = "connections.manage"
    TOOL_RULES_MANAGE = "connections.rules.manage"
    # conversations
    CHAT_USE = "conversations.chat.use"
    CHAT_DRAFT = "conversations.chat.draft"
    FEEDBACK_REVIEW = "conversations.feedback.review"
    INSIGHTS_VIEW = "conversations.insights.view"
    INSIGHTS_MANAGE = "conversations.insights.manage"
    PROJECTS_SHARE_ORG = "conversations.projects.share_org"
    # evaluation
    EVALUATION_VIEW = "evaluation.view"
    EVALUATION_MANAGE = "evaluation.manage"
    # harness
    TASKS_CREATE = "harness.tasks.create"
    TASKS_MANAGE_ALL = "harness.tasks.manage_all"
    TASK_AUTONOMY = "harness.tasks.autonomy"
    TASK_FULL_AUTONOMY = "harness.tasks.full_autonomy"
    TASK_LIMITS = "harness.tasks.limits"
    ACTION_RULES_MANAGE = "harness.actions.manage"
    WEBHOOKS_VIEW = "harness.webhooks.view"
    WEBHOOKS_MANAGE = "harness.webhooks.manage"
    MEMORY_PERSONAL = "harness.memory.personal"
    MEMORY_SHARED = "harness.memory.shared"
    FILES_VIEW_ALL = "harness.files.view_all"
    # analitik (görünümler)
    ANALYTICS_VIEW = "analytics.view"
    VALUE_MANAGE = "analytics.value.manage"
    RUN_DETAIL_VIEW = "analytics.run_detail.view"
    RUN_DETAIL_SETTINGS = "analytics.run_detail.settings"      # `view`'u kapsamaz: ayarı açan içeriği görmez (KAY)
    # voice
    VOICE_USE = "voice.use"
    VOICE_CALLS_VIEW = "voice.calls.view"
    VOICE_LEXICON_MANAGE = "voice.lexicon.manage"
    VOICE_LIBRARY_MANAGE = "voice.library.manage"
    VOICE_BATCHES_VIEW_ALL = "voice.batches.view_all"
    # marketplace, sandbox
    MARKETPLACE_VIEW = "marketplace.view"
    MARKETPLACE_MANAGE = "marketplace.manage"
    SANDBOX_DOMAINS_VIEW = "sandbox.domains.view"
    SANDBOX_DOMAINS_MANAGE = "sandbox.domains.manage"
    # docgen (SM, ADR-108)
    DOCGEN_TEMPLATES_MANAGE = "docgen.templates.manage"


ALL = frozenset(p.value for p in Perm)


@dataclass(frozen=True)
class PermInfo:
    description: str
    roles: tuple[str, ...]          # varsayılan sistem rolleri (owner | admin | member)


_M = ("owner", "admin", "member")
_A = ("owner", "admin")
_O = ("owner",)
CATALOG: dict[Perm, PermInfo] = {
    Perm.USERS_VIEW: PermInfo("Kullanıcıları ve rollerini gör", _A),
    Perm.USERS_MANAGE: PermInfo("Kullanıcı davet et, rol ver, kaldır", _A),
    Perm.USERS_OWNER: PermInfo("Sahip rolünü ver ya da al", _O),
    Perm.ROLES_VIEW: PermInfo("Kurum rollerini, izin kataloğunu ve kişinin neden yetkili olduğunu gör", _A),
    Perm.ROLES_MANAGE: PermInfo("Kurum rolü tanımla, düzenle, sil", _O),
    Perm.GROUPS_MANAGE: PermInfo("Grup aç, sil; gruba üye ve rol ver", _A),
    Perm.API_KEYS_VIEW: PermInfo("Kurum API anahtarlarını gör", _A),
    Perm.API_KEYS_MANAGE: PermInfo("Kurum API anahtarı oluştur, sil", _A),
    Perm.APPROVALS_REVIEW: PermInfo("Onay isteklerini gör, onayla, reddet; dört göz bildirimleri", _A),
    Perm.GUARDRAILS_VIEW: PermInfo("Koruma kurallarını gör", _A),
    Perm.GUARDRAILS_MANAGE: PermInfo("Koruma kurallarını düzenle", _A),
    Perm.GUARDRAILS_FLOOR: PermInfo("Kurum koruma tabanını düzenle ve korumayı tamamen kapat", _O),
    Perm.CATALOG_VIEW: PermInfo("Şablon ve skill kataloğunu, modelleri gör", _M),
    Perm.SSO_VIEW: PermInfo("SSO ayarını gör", _A),
    Perm.SSO_MANAGE: PermInfo("SSO kur, alan adı doğrula, aç / kapat", _O),
    Perm.SSO_GROUPS: PermInfo("SSO grup eşlemesini düzenle", _A),
    Perm.SETTINGS_MANAGE: PermInfo("Kurum ayarlarını değiştir (saat dilimi)", _A),
    Perm.CONTENT_VIEW_ALL: PermInfo("Grup kısıtlı asistan, koleksiyon ve bağlantıları da gör ve kullan", _A),
    Perm.ASSISTANTS_VIEW: PermInfo("Asistanları gör (erişebildiklerini)", _M),
    Perm.ASSISTANTS_MANAGE: PermInfo("Asistan oluştur, düzenle, erişim, görünüm, arşiv, ayarlar", _A),
    Perm.ASSISTANTS_PUBLISH: PermInfo("Asistan yayınla, sürüme dön, dışa aktar", _A),
    Perm.ASSISTANTS_DELETE: PermInfo("Arşivdeki asistanı kalıcı sil", _O),
    Perm.SKILLS_VIEW: PermInfo("Kurum skill'lerini gör", _A),
    Perm.SKILLS_MANAGE: PermInfo("Kurum skill'lerini yönet", _A),
    Perm.COLLECTIONS_VIEW: PermInfo("Koleksiyonları ve dokümanları gör, ara (erişebildiklerini)", _M),
    Perm.COLLECTIONS_MANAGE: PermInfo("Koleksiyon oluştur, düzenle, erişim, arşiv; doküman yükle, Silinenler'e taşı",
                                      _A),
    Perm.COLLECTIONS_DELETE: PermInfo("Arşivdeki koleksiyonu ve dokümanı kalıcı sil (hemen imha)", _O),
    Perm.CONNECTIONS_LINK: PermInfo("Bağlantılara kendi hesabını bağla (OAuth)", _M),
    Perm.CONNECTIONS_VIEW: PermInfo("MCP ve REST API bağlantılarını, araç kurallarını gör", _A),
    Perm.CONNECTIONS_MANAGE: PermInfo("MCP ve REST API bağlantılarını yönet", _A),
    Perm.TOOL_RULES_MANAGE: PermInfo("Kurum araç kurallarını yönet", _A),
    Perm.CHAT_USE: PermInfo("Asistanlarla sohbet et; kendi sohbetleri, ekleri, geri bildirimi", _M),
    Perm.CHAT_DRAFT: PermInfo("Taslak asistanla sohbet et (önizleme)", _A),
    Perm.FEEDBACK_REVIEW: PermInfo("Geri bildirimden öneri al, uygula", _A),
    Perm.INSIGHTS_VIEW: PermInfo("Soru içgörülerini gör", _A),
    Perm.INSIGHTS_MANAGE: PermInfo("Soru içgörüsü ayarını değiştir", _O),
    Perm.PROJECTS_SHARE_ORG: PermInfo("Projeyi tüm kuruma aç (yalnızca görüntüleme); herkesi kapsayan bir departmanla "
                                      "paylaşmak bu izni gerektirmez", _A),
    Perm.EVALUATION_VIEW: PermInfo("Değerlendirme setlerini ve koşuları gör", _A),
    Perm.EVALUATION_MANAGE: PermInfo("Değerlendirme seti ve koşuları yönet", _A),
    Perm.TASKS_CREATE: PermInfo("Görev oluştur; kendi görevlerini yönet", _M),
    Perm.TASKS_MANAGE_ALL: PermInfo("Bütün görevleri gör, durdur; başkasının görevine tetik kur", _A),
    Perm.TASK_AUTONOMY: PermInfo("Görev kademesini değiştir", _A),
    Perm.TASK_FULL_AUTONOMY: PermInfo("Görevi tam özerk kademeye al", _O),
    Perm.TASK_LIMITS: PermInfo("Görev, bütçe ve araç sınırlarını değiştir", _O),
    Perm.ACTION_RULES_MANAGE: PermInfo("İşlem onay kurallarını değiştir", _A),
    Perm.WEBHOOKS_VIEW: PermInfo("Çalıştırma bildirimi adreslerini gör", _A),
    Perm.WEBHOOKS_MANAGE: PermInfo("Çalıştırma bildirimi adreslerini yönet", _A),
    Perm.MEMORY_PERSONAL: PermInfo("Kendi belleğini gör ve düzenle", _M),
    Perm.MEMORY_SHARED: PermInfo("Asistanın paylaşılan belleğini gör ve düzenle", _A),
    Perm.FILES_VIEW_ALL: PermInfo("Başkasının ürettiği dosyaları gör", _A),
    Perm.ANALYTICS_VIEW: PermInfo("Analitik, kullanım, sağlık ve koşu izini kişi adlarıyla gör", _A),
    Perm.VALUE_MANAGE: PermInfo("Değer raporunun dakika değerlerini düzenle", _A),
    Perm.RUN_DETAIL_VIEW: PermInfo("Koşu ayrıntısını görür (erişemediği bağlantı ve koleksiyonların içeriği dahil)",
                                   _O),
    Perm.RUN_DETAIL_SETTINGS: PermInfo("Koşu ayrıntısı kaydını açar, saklama süresini değiştirir", _O),
    Perm.VOICE_USE: PermInfo("Ses özelliklerini kullan: konuşma, deşifre, toplu iş, sesli ajan", _M),
    Perm.VOICE_CALLS_VIEW: PermInfo("Sesli görüşmeleri ve analizlerini gör", _A),
    Perm.VOICE_LEXICON_MANAGE: PermInfo("Kurum telaffuz sözlüğünü yönet", _A),
    Perm.VOICE_LIBRARY_MANAGE: PermInfo("Kurum seslerini yönet", _A),
    Perm.VOICE_BATCHES_VIEW_ALL: PermInfo("Başkasının toplu ses işini gör", _A),
    Perm.MARKETPLACE_VIEW: PermInfo("Pazaryerini ve kurulu ajanları gör", _A),
    Perm.MARKETPLACE_MANAGE: PermInfo("Pazaryerinden ajan kur, kaldır, yapılandır", _A),
    Perm.SANDBOX_DOMAINS_VIEW: PermInfo("Sandbox internet izinlerini gör", _A),
    Perm.SANDBOX_DOMAINS_MANAGE: PermInfo("Sandbox internet izinlerini yönet", _A),
    Perm.DOCGEN_TEMPLATES_MANAGE: PermInfo("Kurum sunum şablonlarını ve logolarını yönet, sunum hazırlamayı aç / kapat",
                                           _A),
}
SYSTEM_ROLES = ("owner", "admin", "member")
# Yönetme / geniş izin → kapsadığı izinler (bir adım; zincir `expand`'de kapanır)
IMPLIES: dict[Perm, tuple[Perm, ...]] = {
    Perm.USERS_MANAGE: (Perm.USERS_VIEW,),
    Perm.USERS_OWNER: (Perm.USERS_VIEW,),
    Perm.ROLES_MANAGE: (Perm.ROLES_VIEW,),
    Perm.GROUPS_MANAGE: (Perm.USERS_VIEW,),      # üye eklemek için kişileri görmek gerekir
    Perm.API_KEYS_MANAGE: (Perm.API_KEYS_VIEW,),
    Perm.GUARDRAILS_MANAGE: (Perm.GUARDRAILS_VIEW,),
    Perm.GUARDRAILS_FLOOR: (Perm.GUARDRAILS_VIEW,),
    Perm.SSO_MANAGE: (Perm.SSO_VIEW,),
    Perm.SSO_GROUPS: (Perm.SSO_VIEW,),
    Perm.ASSISTANTS_MANAGE: (Perm.ASSISTANTS_VIEW,),
    Perm.ASSISTANTS_PUBLISH: (Perm.ASSISTANTS_VIEW,),
    Perm.ASSISTANTS_DELETE: (Perm.ASSISTANTS_VIEW,),
    Perm.SKILLS_MANAGE: (Perm.SKILLS_VIEW,),
    Perm.COLLECTIONS_MANAGE: (Perm.COLLECTIONS_VIEW,),
    Perm.COLLECTIONS_DELETE: (Perm.COLLECTIONS_VIEW,),
    Perm.CONNECTIONS_MANAGE: (Perm.CONNECTIONS_VIEW,),
    Perm.TOOL_RULES_MANAGE: (Perm.CONNECTIONS_VIEW,),
    Perm.CHAT_DRAFT: (Perm.CHAT_USE,),
    Perm.INSIGHTS_MANAGE: (Perm.INSIGHTS_VIEW,),
    Perm.EVALUATION_MANAGE: (Perm.EVALUATION_VIEW,),
    Perm.WEBHOOKS_MANAGE: (Perm.WEBHOOKS_VIEW,),
    Perm.RUN_DETAIL_VIEW: (Perm.ANALYTICS_VIEW,),
    Perm.TASK_FULL_AUTONOMY: (Perm.TASK_AUTONOMY,),
    Perm.MARKETPLACE_MANAGE: (Perm.MARKETPLACE_VIEW,),
    Perm.SANDBOX_DOMAINS_MANAGE: (Perm.SANDBOX_DOMAINS_VIEW,),
}


def expand(perms: Iterable[str]) -> frozenset[str]:
    """Verilen izinler ve kapsadıkları (Keycloak rolü yalnızca `manage` taşısa da `view` geçerli)."""
    out, todo = set(perms), list(perms)
    while todo:
        perm = todo.pop()
        for implied in IMPLIES.get(Perm(perm), ()) if perm in ALL else ():
            if implied.value not in out:
                out.add(implied.value)
                todo.append(implied.value)
    return frozenset(out)


def permissions_for_role(role: str | None) -> frozenset[str]:
    """Sistem rolünün varsayılan izinleri (realm şablonundaki bileşik rol; belirteç taşımayan kimlikler)."""
    if not role:
        return frozenset()
    return expand(p.value for p, info in CATALOG.items() if role in info.roles)
