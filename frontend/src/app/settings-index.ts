import { k, translate } from "@/lib/i18n"
import type { Perm } from "@/lib/permissions"

/** Merkezi ayarlar (MA): bölümler ve aranabilir ayar dizini. Kurumun ayarları `/settings`'da bölüm bölüm; asistana ve
 * göreve özgü ayarlar nesnenin kendisinde, dizinde bağlantıyla. Etiketler çeviri anahtarı; arama iki dilde, Türkçe
 * büyük / küçük harf ve aksan duyarsız. Yetki backend'de; `perm` yalnızca arayüz kolaylığı (izin yoksa gizli; rol
 * adı değil, TL 2026-11-18). Bölüm, içinde görünen ayar varsa görünür. */
export const SETTINGS_SECTIONS = [
  { id: "assistants", label: k("Asistanlar") },
  { id: "memory", label: k("Belleğim") },
  { id: "tasks", label: k("Görevler") },
  { id: "org", label: k("Kurum") },
  { id: "roles", label: k("Roller") },
  { id: "groups", label: k("Gruplar") },
  { id: "access-history", label: k("Erişim geçmişi") },
  { id: "integration", label: k("Entegrasyon") },
] as const

export type SettingsSection = (typeof SETTINGS_SECTIONS)[number]["id"]
/** Aramada sonucun yeri: ayar bölümü ya da ayrı sayfa (Koruma ana menüde) */
export type SettingsArea = SettingsSection | "guard"
export const AREA_LABELS: Record<"guard", string> = { guard: k("Koruma") }

export interface SettingEntry {
  /** Bölümdeki öğenin DOM kimliği (`/settings?bolum=…#id`); `to` varsa başka sayfaya bağlantı */
  id: string
  section: SettingsArea
  title: string
  description: string
  /** Aramada ek sözcükler (çeviri değil; iki dilde de yazılır) */
  keywords: string[]
  to?: "/assistants" | "/tasks" | "/analytics" | "/users" | "/approvals" | "/tools" | "/api-keys" | "/guardrails"
  /** Görmek için gereken izin (yoksa herkes) */
  perm?: Perm
}

export const SETTINGS: SettingEntry[] = [
  {
    id: "my-memory",
    perm: "harness.memory.personal",
    section: "memory",
    title: k("Belleğim"),
    description: k("Asistanların senin için tuttuğu notları gör, düzelt, sil ya da kapat."),
    keywords: ["memory", "bellek", "not", "kvkk", "gizlilik", "privacy", "hatırla", "remember"],
  },
  {
    id: "org-instructions",
    perm: "studio.assistants.manage",
    section: "assistants",
    title: k("Kurum talimatı"),
    description: k("Kurumun bütün asistanlarına eklenen talimat."),
    keywords: ["prompt", "instruction", "sistem", "talimat", "agent"],
  },
  {
    id: "publish-rules",
    perm: "studio.assistants.publish",
    section: "assistants",
    title: k("Yayın ve dört göz kuralları"),
    description: k("Yayın öncesi değerlendirme ve ikinci onay şartları."),
    keywords: ["publish", "four eyes", "onay", "approval", "yayımla", "dört göz"],
  },
  {
    id: "wait-phrases",
    perm: "studio.assistants.manage",
    section: "assistants",
    title: k("Bekleme ifadeleri"),
    description: k("Asistan çalışırken sohbette görünen durum satırı ve sesli görüşmedeki ara cümleler."),
    keywords: ["wait", "filler", "bekleme", "ara cümle", "sessizlik", "silence", "ses", "voice", "durum"],
  },
  {
    id: "general-assistant",
    perm: "studio.assistants.manage",
    section: "assistants",
    title: k("Genel asistan"),
    description: k("Sohbetteki varsayılan asistan."),
    keywords: ["general assistant", "sohbet", "chat", "varsayılan", "default", "ad", "name", "simge", "icon", "avatar"],
  },
  {
    id: "tool-limits",
    perm: "studio.assistants.manage",
    section: "assistants",
    title: k("Araç kullanım sınırları"),
    description: k("Bir cevapta toplam araç çağrısı ve aynı aracın kaç kez çağrılabileceği."),
    keywords: ["tool limits", "tool calls", "araç çağrısı", "sınır", "limit", "tekrar", "kod çalıştırma", "arama"],
  },
  {
    id: "full-autonomy",
    perm: "harness.tasks.create",
    section: "tasks",
    title: k("Tam otonomi"),
    description: k("Görevlerin onaysız yazmasına kurum düzeyinde izin ve acil durdurma."),
    keywords: ["autonomy", "kademe 4", "level", "otonom", "durdur", "stop", "görev", "task"],
  },
  {
    id: "task-limits",
    perm: "harness.tasks.create",
    section: "tasks",
    title: k("Görev ayarları"),
    description: k("Kademe 3–4 eşikleri, onaysız yazma sınırları, e-posta."),
    keywords: ["task limits", "eşik", "threshold", "kademe", "sınır", "limit", "görev", "task"],
  },
  {
    id: "guard-rules",
    perm: "platform.guardrails.view",
    section: "guard",
    to: "/guardrails",
    title: k("Koruma kuralları"),
    description: k("Kişisel verinin maskelenmesi ya da isteğin engellenmesi (KVKK)."),
    keywords: ["guardrails", "kvkk", "pii", "maskele", "mask", "tckn", "iban", "kişisel veri"],
  },
  {
    id: "internet-access",
    perm: "sandbox.domains.view",
    section: "guard",
    to: "/guardrails",
    title: k("İnternet erişimi"),
    description: k("Kod çalıştırma ve web tarayıcısının çıkabileceği alan adları; izin ya da engel listesi."),
    keywords: ["internet", "alan adı", "domain", "allowlist", "izin listesi", "engel", "block", "tarayıcı", "browser"],
  },
  {
    id: "tenant-logo",
    perm: "platform.settings.manage",
    section: "org",
    title: k("Kurum logosu"),
    description: k("Menünün üstünde, kurum adının yanında görünür."),
    keywords: ["logo", "marka", "brand", "görsel", "image", "menü", "menu"],
  },
  {
    id: "tenant-timezone",
    perm: "platform.settings.manage",
    section: "org",
    title: k("Saat dilimi"),
    description: k("Görev saatleri, günlük sınır, aylık kullanım dönemi ve analitik bu dilimle."),
    keywords: ["saat dilimi", "timezone", "time zone", "zaman", "saat", "cron", "iana"],
  },
  {
    id: "image-input",
    perm: "platform.settings.manage",
    section: "org",
    title: k("Sohbette resim"),
    description: k("Kişilerin sohbete resim eklemesini aç / kapat; kapalıyken resim hiçbir yoldan modele gitmez."),
    keywords: ["resim", "görsel", "image", "vision", "fotoğraf", "ekran görüntüsü", "screenshot", "exif"],
  },
  {
    id: "run-detail",
    perm: "analytics.run_detail.settings",
    section: "org",
    title: k("Koşu ayrıntısı kaydı"),
    description: k("Asistanların çalıştırdığı komut ve aramaların maskelenerek saklanması; saklama süresi."),
    keywords: ["run detail", "koşu", "kayıt", "saklama", "retention", "komut", "command", "denetim", "audit", "maske"],
  },
  {
    id: "enterprise-login",
    perm: "platform.sso.view",
    section: "org",
    title: k("Kurumsal giriş (SSO)"),
    description: k("Entra ID, AD FS, Google Workspace ya da Okta ile giriş."),
    keywords: ["sso", "saml", "oidc", "entra", "azure", "okta", "google", "giriş", "login"],
  },
  {
    id: "presentation-templates",
    perm: "docgen.templates.manage",
    section: "org",
    title: k("Sunum şablonları"),
    description: k("Kurumda sunum hazırlamayı aç / kapat; sunumların kurum şablonu (.pptx / .potx) ve logosu."),
    keywords: [
      "presentation",
      "sunum",
      "powerpoint",
      "pptx",
      "potx",
      "şablon",
      "template",
      "slayt",
      "slide",
      "logo",
      "sunum hazırlama",
      "presentations allowed",
    ],
  },
  {
    id: "tenant-roles",
    perm: "platform.roles.view",
    section: "roles",
    title: k("Roller"),
    description: k("Kurum rolleri ve izinleri; rolü kişiye ya da gruba ver."),
    keywords: ["roles", "rol", "izin", "permission", "yetki", "rbac", "erişim", "access"],
  },
  {
    id: "tenant-groups",
    perm: "platform.users.view",
    section: "groups",
    title: k("Gruplar"),
    description: k("Grup aç, üye ekle, gruba rol ver."),
    keywords: ["groups", "grup", "ekip", "team", "üye", "member", "rol", "role"],
  },
  {
    id: "tenant-access-history",
    perm: "platform.roles.view",
    section: "access-history",
    title: k("Erişim geçmişi"),
    description: k("Kim kime hangi rolü verdi; kişilerin kazandığı ve kaybettiği izinler."),
    keywords: ["history", "geçmiş", "audit", "denetim", "log", "rol", "role", "izin", "permission", "yetki"],
  },
  {
    id: "users",
    perm: "platform.users.view",
    section: "org",
    title: k("Kullanıcılar"),
    description: k("Davet, rol ve erişim."),
    keywords: ["users", "davet", "invite", "rol", "role", "üye", "member"],
    to: "/users",
  },
  {
    id: "approval-requests",
    perm: "platform.approvals.review",
    section: "org",
    title: k("Onay istekleri"),
    description: k("Dört göz kuralıyla bekleyen değişiklikler."),
    keywords: ["change requests", "approval", "dört göz", "onay"],
    to: "/approvals",
  },
  {
    id: "tools",
    perm: "connections.view",
    section: "integration",
    title: k("Araçlar"),
    description: k("Asistanların kullandığı sistemler (Jira, Confluence, …) ve yazma izinleri."),
    keywords: ["mcp", "connection", "bağlantı", "jira", "confluence", "araç", "tool"],
    to: "/tools",
  },
  {
    id: "api-keys",
    perm: "platform.api_keys.view",
    section: "integration",
    title: k("API anahtarları ve webhook'lar"),
    description: k("Uygulamandan erişim ve olay bildirimleri."),
    keywords: ["api key", "anahtar", "webhook", "token"],
    to: "/api-keys",
  },
  {
    id: "web-browser",
    perm: "studio.assistants.manage",
    section: "guard",
    title: k("Web tarayıcısı (asistan)"),
    description: k("Her asistanın Yetenekler adımında açılır; siteler İnternet erişimi kuralıyla."),
    keywords: ["browser", "tarayıcı", "playwright", "web"],
    to: "/assistants",
  },
  {
    id: "code-run",
    perm: "studio.assistants.manage",
    section: "guard",
    title: k("Kod çalıştırma (asistan)"),
    description: k("Her asistanın Yetenekler adımında açılır; internete çıkış İnternet erişimi kuralıyla."),
    keywords: ["code", "sandbox", "kod", "python", "internete çıkabilir"],
    to: "/assistants",
  },
  {
    id: "question-insights",
    perm: "analytics.view",
    section: "assistants",
    title: k("Soru içgörüleri (asistan)"),
    description: k("Analitik › asistan görünümünde, asistan başına açılır."),
    keywords: ["insights", "analitik", "analytics", "soru", "question"],
    to: "/analytics",
  },
]

/** Türkçe duyarsız biçim: küçük harf (tr), aksanlar ve ı/i farkı atılır. */
export function fold(text: string): string {
  return text.toLocaleLowerCase("tr").normalize("NFD").replace(/\p{M}/gu, "").replace(/ı/g, "i")
}

/** Sorguya uyan ayarlar: her sözcük başlıkta, açıklamada ya da anahtar sözcüklerde (Türkçe ve çevirisi) geçmeli. */
export function searchSettings(
  query: string,
  permissions: readonly string[],
  entries: SettingEntry[] = SETTINGS
): SettingEntry[] {
  const words = fold(query).split(/\s+/).filter(Boolean)
  if (!words.length) return []
  return entries
    .filter((e) => visibleTo(e, permissions))
    .filter((e) => {
      const hay = fold([e.title, translate(e.title), e.description, translate(e.description), ...e.keywords].join(" "))
      return words.every((w) => hay.includes(w))
    })
}

/** Ayar bu izinlerle görünür mü (izin istemiyorsa herkes). */
export function visibleTo(entry: { perm?: Perm }, permissions: readonly string[]): boolean {
  return !entry.perm || permissions.includes(entry.perm)
}

/** Bölüm, içinde görünen bir ayar varsa görünür. */
export function visibleSections(permissions: readonly string[]) {
  return SETTINGS_SECTIONS.filter((s) => SETTINGS.some((e) => e.section === s.id && visibleTo(e, permissions)))
}
