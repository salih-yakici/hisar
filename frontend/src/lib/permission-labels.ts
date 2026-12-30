/**
 * İzin ve modül adları (YT2): katalog (`GET /settings/permissions`) Türkçe açıklama döner; arayüz çeviri anahtarını
 * buradan alır (ADR-023). Açıklamalar backend `hisar_core/permissions.py` CATALOG ile aynı metin; listede olmayan izin
 * (yeni eklenmiş, ön yüz henüz güncellenmemiş) sunucunun açıklamasıyla görünür. Roller, Gruplar ve kişinin Erişim
 * sekmesi ortak kullanır.
 */
import { k } from "@/lib/i18n"
import type { Perm } from "@/lib/permissions"
import { lookup } from "@/lib/lookup"

const PERMISSION_LABELS: Record<Perm, string> = {
  "platform.users.view": k("Kullanıcıları ve rollerini gör"),
  "platform.users.manage": k("Kullanıcı davet et, rol ver, kaldır"),
  "platform.users.owner": k("Sahip rolünü ver ya da al"),
  "platform.roles.view": k("Kurum rollerini, izin kataloğunu ve kişinin neden yetkili olduğunu gör"),
  "platform.roles.manage": k("Kurum rolü tanımla, düzenle, sil"),
  "platform.groups.manage": k("Grup aç, sil; gruba üye ve rol ver"),
  "platform.api_keys.view": k("Kurum API anahtarlarını gör"),
  "platform.api_keys.manage": k("Kurum API anahtarı oluştur, sil"),
  "platform.approvals.review": k("Onay isteklerini gör, onayla, reddet; dört göz bildirimleri"),
  "platform.guardrails.view": k("Koruma kurallarını gör"),
  "platform.guardrails.manage": k("Koruma kurallarını düzenle"),
  "platform.guardrails.floor": k("Kurum koruma tabanını düzenle ve korumayı tamamen kapat"),
  "platform.catalog.view": k("Şablon ve skill kataloğunu, modelleri gör"),
  "platform.sso.view": k("SSO ayarını gör"),
  "platform.sso.manage": k("SSO kur, alan adı doğrula, aç / kapat"),
  "platform.sso.groups": k("SSO grup eşlemesini düzenle"),
  "platform.settings.manage": k("Kurum ayarlarını değiştir (saat dilimi)"),
  "content.view_all": k("Grup kısıtlı asistan, koleksiyon ve bağlantıları da gör ve kullan"),
  "studio.assistants.view": k("Asistanları gör (erişebildiklerini)"),
  "studio.assistants.manage": k("Asistan oluştur, düzenle, erişim, görünüm, arşiv, ayarlar"),
  "studio.assistants.publish": k("Asistan yayınla, sürüme dön, dışa aktar"),
  "studio.assistants.delete": k("Arşivdeki asistanı kalıcı sil"),
  "studio.skills.view": k("Kurum skill'lerini gör"),
  "studio.skills.manage": k("Kurum skill'lerini yönet"),
  "knowledge.collections.view": k("Koleksiyonları ve dokümanları gör, ara (erişebildiklerini)"),
  "knowledge.collections.manage": k("Koleksiyon oluştur, düzenle, erişim, arşiv; doküman yükle, Silinenler'e taşı"),
  "knowledge.collections.delete": k("Arşivdeki koleksiyonu ve dokümanı kalıcı sil (hemen imha)"),
  "connections.links.own": k("Bağlantılara kendi hesabını bağla (OAuth)"),
  "connections.view": k("MCP ve REST API bağlantılarını, araç kurallarını gör"),
  "connections.manage": k("MCP ve REST API bağlantılarını yönet"),
  "connections.rules.manage": k("Kurum araç kurallarını yönet"),
  "conversations.chat.use": k("Asistanlarla sohbet et; kendi sohbetleri, ekleri, geri bildirimi"),
  "conversations.chat.draft": k("Taslak asistanla sohbet et (önizleme)"),
  "conversations.feedback.review": k("Geri bildirimden öneri al, uygula"),
  "conversations.insights.view": k("Soru içgörülerini gör"),
  "conversations.insights.manage": k("Soru içgörüsü ayarını değiştir"),
  "conversations.projects.share_org": k(
    "Projeyi tüm kuruma aç (yalnızca görüntüleme); herkesi kapsayan bir departmanla paylaşmak bu izni gerektirmez"
  ),
  "evaluation.view": k("Değerlendirme setlerini ve koşuları gör"),
  "evaluation.manage": k("Değerlendirme seti ve koşuları yönet"),
  "harness.tasks.create": k("Görev oluştur; kendi görevlerini yönet"),
  "harness.tasks.manage_all": k("Bütün görevleri gör, durdur; başkasının görevine tetik kur"),
  "harness.tasks.autonomy": k("Görev kademesini değiştir"),
  "harness.tasks.full_autonomy": k("Görevi tam özerk kademeye al"),
  "harness.tasks.limits": k("Görev, bütçe ve araç sınırlarını değiştir"),
  "harness.actions.manage": k("İşlem onay kurallarını değiştir"),
  "harness.webhooks.view": k("Çalıştırma bildirimi adreslerini gör"),
  "harness.webhooks.manage": k("Çalıştırma bildirimi adreslerini yönet"),
  "harness.memory.personal": k("Kendi belleğini gör ve düzenle"),
  "harness.memory.shared": k("Asistanın paylaşılan belleğini gör ve düzenle"),
  "harness.files.view_all": k("Başkasının ürettiği dosyaları gör"),
  "analytics.view": k("Analitik, kullanım, sağlık ve koşu izini kişi adlarıyla gör"),
  "analytics.value.manage": k("Değer raporunun dakika değerlerini düzenle"),
  "analytics.run_detail.view": k("Koşu ayrıntısını görür (erişemediği bağlantı ve koleksiyonların içeriği dahil)"),
  "analytics.run_detail.settings": k("Koşu ayrıntısı kaydını açar, saklama süresini değiştirir"),
  "voice.use": k("Ses özelliklerini kullan: konuşma, deşifre, toplu iş, sesli ajan"),
  "voice.calls.view": k("Sesli görüşmeleri ve analizlerini gör"),
  "voice.lexicon.manage": k("Kurum telaffuz sözlüğünü yönet"),
  "voice.library.manage": k("Kurum seslerini yönet"),
  "voice.batches.view_all": k("Başkasının toplu ses işini gör"),
  "marketplace.view": k("Pazaryerini ve kurulu ajanları gör"),
  "marketplace.manage": k("Pazaryerinden ajan kur, kaldır, yapılandır"),
  "sandbox.domains.view": k("Sandbox internet izinlerini gör"),
  "sandbox.domains.manage": k("Sandbox internet izinlerini yönet"),
  "docgen.templates.manage": k("Kurum sunum şablonlarını ve logolarını yönet, sunum hazırlamayı aç / kapat"),
}

/** Modül (iznin ilk parçası) → ekrandaki grup başlığı. Sıra ekrandaki sıradır. */
const MODULE_LABELS = {
  platform: k("Kurum ve erişim"),
  content: k("Kurum içeriği"),
  studio: k("Asistanlar ve skill'ler"),
  knowledge: k("Bilgi tabanı"),
  connections: k("Bağlantılar"),
  conversations: k("Sohbet"),
  evaluation: k("Değerlendirme"),
  harness: k("Görevler ve bellek"),
  analytics: k("Analitik"),
  voice: k("Ses"),
  marketplace: k("Pazaryeri"),
  sandbox: k("Kod çalıştırma"),
  docgen: k("Sunumlar"),
} as const

const MODULE_ORDER = Object.keys(MODULE_LABELS)

/** Çeviri anahtarı (t ile çevrilir); bilinmeyen izin için sunucunun açıklaması, o da yoksa adı. */
export function permissionLabel(name: string, fallback?: string): string {
  return (PERMISSION_LABELS as Record<string, string>)[name] ?? fallback ?? name
}

export function moduleLabel(module: string): string {
  return lookup(MODULE_LABELS, module) ?? module
}

/** Modüle göre gruplar (bilinen modüller önce, kendi sırasıyla; bilinmeyenler sonda, ada göre). */
export function groupByModule<T>(items: readonly T[], moduleOf: (item: T) => string): [string, T[]][] {
  const groups = new Map<string, T[]>()
  for (const item of items) {
    const m = moduleOf(item)
    groups.set(m, [...(groups.get(m) ?? []), item])
  }
  const rank = (m: string) => (MODULE_ORDER.includes(m) ? MODULE_ORDER.indexOf(m) : MODULE_ORDER.length)
  return [...groups].sort(([a], [b]) => rank(a) - rank(b) || a.localeCompare(b))
}

/** İzin adının modülü (ilk parça). */
export const moduleOf = (name: string) => name.split(".")[0] ?? name

/** Sistem rolleri (`rol:owner|admin|member`) ekranda bu adla; kurum rolü kendi görünen adıyla. */
export const SYSTEM_ROLE_LABELS = {
  owner: k("Sahip"),
  admin: k("Yönetici"),
  member: k("Üye"),
} as const

/** Keycloak rol adı → API anahtarı ve türü (`rol:owner` → owner, `rol:k-finans` → finans); rol değilse null. */
export function parseRoleName(name: string): { key: string; system: boolean } | null {
  if (name.startsWith("rol:k-")) return { key: name.slice("rol:k-".length), system: false }
  if (name.startsWith("rol:")) return { key: name.slice("rol:".length), system: true }
  return null
}
