"""Hazır roller (RS, TL 2026-11-21): her kurumda bir kez açılan, kurumun sıradan özel rolleri (`rol:k-<anahtar>`).

Kurum adını, açıklamasını, izinlerini değiştirir, siler; açılış yalnızca realm'de işaret yoksa yapılır (silinen ya da
değiştirilen rol eşitlemede geri gelmez, ezilmez). Yeni izin hazır role kendiliğinden eklenmez: rol kurumundur.
Silme izinleri (`*.delete`) ve sahiplik hiçbirinde yok; sohbet hepsinde.
"""
from __future__ import annotations

from collections.abc import Iterable

from hisar_core.permissions import Perm
from modules.platform.domain.roles import TenantRole, custom_role_name

DEFAULT_ROLES_VERSION = "1"         # realm işaretine yazılır; işaret varsa açılış yok (ileride rol başına sürüm)
DEFAULT_ROLES_MARKER = "hisar.default_roles"

_CHAT = (Perm.CHAT_USE,)
# Denetçi: kurumun salt okunur görünümü. Açık liste (denetim önerisi): katalogdaki her `.view` izni ya buradadır ya
# AUDITOR_EXCLUDED'da — yeni `.view` izni bilinçli karar ister (test). Geniş içerik veren `view_all` izinleri yok.
AUDITOR_VIEWS: tuple[Perm, ...] = (
    Perm.USERS_VIEW, Perm.ROLES_VIEW, Perm.API_KEYS_VIEW, Perm.GUARDRAILS_VIEW, Perm.CATALOG_VIEW, Perm.SSO_VIEW,
    Perm.ASSISTANTS_VIEW, Perm.SKILLS_VIEW, Perm.COLLECTIONS_VIEW, Perm.CONNECTIONS_VIEW, Perm.INSIGHTS_VIEW,
    Perm.EVALUATION_VIEW, Perm.WEBHOOKS_VIEW, Perm.ANALYTICS_VIEW, Perm.VOICE_CALLS_VIEW, Perm.MARKETPLACE_VIEW,
    Perm.SANDBOX_DOMAINS_VIEW)
# Bilerek dışarıda: koşu ayrıntısı (KAY, ADR-112) erişilemeyen bağlantı ve koleksiyonların içeriğini de gösterir
AUDITOR_EXCLUDED: frozenset[Perm] = frozenset({Perm.RUN_DETAIL_VIEW})

_SPEC: tuple[tuple[str, str, str, tuple[Perm, ...]], ...] = (
    ("asistan-tasarimcisi", "Asistan tasarımcısı",
     "Asistan kurar, düzenler, yayınlar ve ölçer; koleksiyon, bağlantı ve skill'leri görür.",
     (Perm.ASSISTANTS_MANAGE, Perm.ASSISTANTS_PUBLISH, Perm.SKILLS_VIEW, Perm.COLLECTIONS_VIEW,
      Perm.CONNECTIONS_VIEW, Perm.EVALUATION_MANAGE, Perm.FEEDBACK_REVIEW)),
    ("ses-editoru", "Ses editörü",
     "Ses kütüphanesini ve okunuş sözlüğünü yönetir, sesli görüşmeleri görür; asistanları görür.",
     (Perm.VOICE_USE, Perm.VOICE_LIBRARY_MANAGE, Perm.VOICE_LEXICON_MANAGE, Perm.VOICE_CALLS_VIEW,
      Perm.ASSISTANTS_VIEW)),
    ("bilgi-tabani-yoneticisi", "Bilgi tabanı yöneticisi",
     "Koleksiyon açar, doküman yükler, düzenler ve arşivler.",
     (Perm.COLLECTIONS_MANAGE,)),
    ("entegrasyon-yoneticisi", "Entegrasyon yöneticisi",
     "Bağlantıları, araç kurallarını, pazaryeri ajanlarını, webhook'ları ve sandbox internet izinlerini yönetir.",
     (Perm.CONNECTIONS_MANAGE, Perm.TOOL_RULES_MANAGE, Perm.MARKETPLACE_MANAGE, Perm.WEBHOOKS_MANAGE,
      Perm.SANDBOX_DOMAINS_MANAGE)),
    ("kalite-sorumlusu", "Kalite sorumlusu",
     "Değerlendirme setlerini ve koşularını yönetir, geri bildirimi, soru içgörülerini ve analitiği izler.",
     (Perm.EVALUATION_MANAGE, Perm.FEEDBACK_REVIEW, Perm.INSIGHTS_VIEW, Perm.ANALYTICS_VIEW, Perm.ASSISTANTS_VIEW)),
    ("gorev-operatoru", "Görev operatörü",
     "Görev oluşturur, kurumdaki bütün görevleri yönetir, görevlere özerklik verir (tam özerklik hariç).",
     (Perm.TASKS_CREATE, Perm.TASKS_MANAGE_ALL, Perm.TASK_AUTONOMY)),
    ("denetci", "Denetçi",
     "Kurumdaki ayarları, kişileri, rolleri, asistanları ve analitiği salt okunur görür; hiçbir şeyi değiştiremez.",
     AUDITOR_VIEWS),
)

DEFAULT_ROLES: tuple[TenantRole, ...] = tuple(
    TenantRole(custom_role_name(key), name, description, frozenset(p.value for p in (*perms, *_CHAT)))
    for key, name, description, perms in _SPEC)



def plan_seed(existing: Iterable[str], custom_count: int, roles_max: int,
              permissions_max: int) -> tuple[list[TenantRole], list[tuple[str, str]]]:
    """Açılacak hazır roller ve açılmayanlar (ad, neden): aynı adlı kurum rolü varsa `exists` (dokunulmaz), rol
    başına izin sınırına sığmıyorsa `role_permission_limit`, kurumun rol sınırı dolduysa `role_limit_reached`
    (denetim bulgusu 1: açılış kurum kısıtlarını aşmaz; açılmayan bir daha denenmez, kurum isterse elle açar)."""
    have, room = set(existing), roles_max - custom_count
    create: list[TenantRole] = []
    skipped: list[tuple[str, str]] = []
    for role in DEFAULT_ROLES:
        if role.name in have:
            skipped.append((role.name, "exists"))
        elif len(role.permissions) > permissions_max:
            skipped.append((role.name, "role_permission_limit"))
        elif len(create) >= room:
            skipped.append((role.name, "role_limit_reached"))
        else:
            create.append(role)
    return create, skipped
