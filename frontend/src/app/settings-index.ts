import { k, translate } from "@/lib/i18n"

/** Merkezi ayarlar (MA): bölümler ve aranabilir ayar dizini. Kurumun ayarları `/settings`'da bölüm bölüm; asistana ve
 * göreve özgü ayarlar nesnenin kendisinde, dizinde bağlantıyla. Etiketler çeviri anahtarı; arama iki dilde, Türkçe
 * büyük / küçük harf ve aksan duyarsız. Yetki backend'de; `managerOnly` yalnızca arayüz kolaylığı. */
export const SETTINGS_SECTIONS = [
  { id: "assistants", label: k("Asistanlar"), managerOnly: true },
  { id: "memory", label: k("Belleğim"), managerOnly: false },
  { id: "tasks", label: k("Görevler"), managerOnly: false },
  { id: "org", label: k("Kurum"), managerOnly: false },
  { id: "integration", label: k("Entegrasyon"), managerOnly: false },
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
  to?: "/assistants" | "/tasks" | "/analytics" | "/users" | "/approvals" | "/mcp" | "/api-keys" | "/guardrails"
  managerOnly?: boolean
}

export const SETTINGS: SettingEntry[] = [
  {
    id: "my-memory",
    section: "memory",
    title: k("Belleğim"),
    description: k("Asistanların senin için tuttuğu notları gör, düzelt, sil ya da kapat."),
    keywords: ["memory", "bellek", "not", "kvkk", "gizlilik", "privacy", "hatırla", "remember"],
  },
  {
    id: "org-instructions",
    section: "assistants",
    title: k("Kurum talimatı"),
    description: k("Kurumun bütün asistanlarına eklenen talimat."),
    keywords: ["prompt", "instruction", "sistem", "talimat", "agent"],
    managerOnly: true,
  },
  {
    id: "publish-rules",
    section: "assistants",
    title: k("Yayın ve dört göz kuralları"),
    description: k("Yayın öncesi değerlendirme ve ikinci onay şartları."),
    keywords: ["publish", "four eyes", "onay", "approval", "yayımla", "dört göz"],
    managerOnly: true,
  },
  {
    id: "wait-phrases",
    section: "assistants",
    title: k("Bekleme ifadeleri"),
    description: k("Asistan çalışırken sohbette görünen durum satırı ve sesli görüşmedeki ara cümleler."),
    keywords: ["wait", "filler", "bekleme", "ara cümle", "sessizlik", "silence", "ses", "voice", "durum"],
    managerOnly: true,
  },
  {
    id: "general-assistant",
    section: "assistants",
    title: k("Genel asistan"),
    description: k("Sohbetteki varsayılan asistan."),
    keywords: ["general assistant", "sohbet", "chat", "varsayılan", "default"],
    managerOnly: true,
  },
  {
    id: "full-autonomy",
    section: "tasks",
    title: k("Tam otonomi"),
    description: k("Görevlerin onaysız yazmasına kurum düzeyinde izin ve acil durdurma."),
    keywords: ["autonomy", "kademe 4", "level", "otonom", "durdur", "stop", "görev", "task"],
  },
  {
    id: "task-limits",
    section: "tasks",
    title: k("Görev ayarları"),
    description: k("Kademe 3–4 eşikleri, onaysız yazma sınırları, e-posta."),
    keywords: ["task limits", "eşik", "threshold", "kademe", "sınır", "limit", "görev", "task"],
  },
  {
    id: "guard-rules",
    section: "guard",
    to: "/guardrails",
    title: k("Koruma kuralları"),
    description: k("Kişisel verinin maskelenmesi ya da isteğin engellenmesi (KVKK)."),
    keywords: ["guardrails", "kvkk", "pii", "maskele", "mask", "tckn", "iban", "kişisel veri"],
  },
  {
    id: "internet-access",
    section: "guard",
    to: "/guardrails",
    title: k("İnternet erişimi"),
    description: k("Kod çalıştırma ve web tarayıcısının çıkabileceği alan adları; izin ya da engel listesi."),
    keywords: ["internet", "alan adı", "domain", "allowlist", "izin listesi", "engel", "block", "tarayıcı", "browser"],
    managerOnly: true,
  },
  {
    id: "enterprise-login",
    section: "org",
    title: k("Kurumsal giriş (SSO)"),
    description: k("Entra ID, AD FS, Google Workspace ya da Okta ile giriş."),
    keywords: ["sso", "saml", "oidc", "entra", "azure", "okta", "google", "giriş", "login"],
    managerOnly: true,
  },
  {
    id: "users",
    section: "org",
    title: k("Kullanıcılar"),
    description: k("Davet, rol ve erişim."),
    keywords: ["users", "davet", "invite", "rol", "role", "üye", "member"],
    to: "/users",
  },
  {
    id: "approval-requests",
    section: "org",
    title: k("Onay istekleri"),
    description: k("Dört göz kuralıyla bekleyen değişiklikler."),
    keywords: ["change requests", "approval", "dört göz", "onay"],
    to: "/approvals",
    managerOnly: true,
  },
  {
    id: "mcp",
    section: "integration",
    title: k("MCP bağlantıları"),
    description: k("Asistanların kullandığı sistemler (Jira, Confluence, …) ve yazma izinleri."),
    keywords: ["mcp", "connection", "bağlantı", "jira", "confluence", "araç", "tool"],
    to: "/mcp",
    managerOnly: true,
  },
  {
    id: "api-keys",
    section: "integration",
    title: k("API anahtarları ve webhook'lar"),
    description: k("Uygulamandan erişim ve olay bildirimleri."),
    keywords: ["api key", "anahtar", "webhook", "token"],
    to: "/api-keys",
  },
  {
    id: "web-browser",
    section: "guard",
    title: k("Web tarayıcısı (asistan)"),
    description: k("Her asistanın Yetenekler adımında açılır; siteler İnternet erişimi kuralıyla."),
    keywords: ["browser", "tarayıcı", "playwright", "web"],
    to: "/assistants",
    managerOnly: true,
  },
  {
    id: "code-run",
    section: "guard",
    title: k("Kod çalıştırma (asistan)"),
    description: k("Her asistanın Yetenekler adımında açılır; internete çıkış İnternet erişimi kuralıyla."),
    keywords: ["code", "sandbox", "kod", "python", "internete çıkabilir"],
    to: "/assistants",
    managerOnly: true,
  },
  {
    id: "question-insights",
    section: "assistants",
    title: k("Soru içgörüleri (asistan)"),
    description: k("Analitik › asistan görünümünde, asistan başına açılır."),
    keywords: ["insights", "analitik", "analytics", "soru", "question"],
    to: "/analytics",
    managerOnly: true,
  },
]

/** Türkçe duyarsız biçim: küçük harf (tr), aksanlar ve ı/i farkı atılır. */
export function fold(text: string): string {
  return text.toLocaleLowerCase("tr").normalize("NFD").replace(/\p{M}/gu, "").replace(/ı/g, "i")
}

/** Sorguya uyan ayarlar: her sözcük başlıkta, açıklamada ya da anahtar sözcüklerde (Türkçe ve çevirisi) geçmeli. */
export function searchSettings(query: string, manager: boolean, entries: SettingEntry[] = SETTINGS): SettingEntry[] {
  const words = fold(query).split(/\s+/).filter(Boolean)
  if (!words.length) return []
  return entries
    .filter((e) => manager || !e.managerOnly)
    .filter((e) => {
      const hay = fold([e.title, translate(e.title), e.description, translate(e.description), ...e.keywords].join(" "))
      return words.every((w) => hay.includes(w))
    })
}
