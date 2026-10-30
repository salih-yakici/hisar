import { k, translate } from "@/lib/i18n"

/** Merkezi ayarlar (MA): bölümler ve aranabilir ayar dizini. Kurumun ayarları `/ayarlar`'da bölüm bölüm; asistana ve
 * göreve özgü ayarlar nesnenin kendisinde, dizinde bağlantıyla. Etiketler çeviri anahtarı; arama iki dilde, Türkçe
 * büyük / küçük harf ve aksan duyarsız. Yetki backend'de; `managerOnly` yalnızca arayüz kolaylığı. */
export const SETTINGS_SECTIONS = [
  { id: "asistanlar", label: k("Asistanlar"), managerOnly: true },
  { id: "gorevler", label: k("Görevler"), managerOnly: false },
  { id: "guvenlik", label: k("Güvenlik"), managerOnly: false },
  { id: "kurum", label: k("Kurum"), managerOnly: false },
  { id: "entegrasyon", label: k("Entegrasyon"), managerOnly: false },
] as const

export type SettingsSection = (typeof SETTINGS_SECTIONS)[number]["id"]

export interface SettingEntry {
  /** Bölümdeki öğenin DOM kimliği (`/ayarlar?bolum=…#id`); `to` varsa başka sayfaya bağlantı */
  id: string
  section: SettingsSection
  title: string
  description: string
  /** Aramada ek sözcükler (çeviri değil; iki dilde de yazılır) */
  keywords: string[]
  to?: "/asistanlar" | "/gorevler" | "/analitik" | "/kullanicilar" | "/onaylar" | "/mcp" | "/anahtarlar"
  managerOnly?: boolean
}

export const SETTINGS: SettingEntry[] = [
  {
    id: "kurum-talimati",
    section: "asistanlar",
    title: k("Kurum talimatı"),
    description: k("Kurumun bütün asistanlarına eklenen talimat."),
    keywords: ["prompt", "instruction", "sistem", "talimat", "agent"],
    managerOnly: true,
  },
  {
    id: "yayin-kurallari",
    section: "asistanlar",
    title: k("Yayın ve dört göz kuralları"),
    description: k("Yayın öncesi değerlendirme ve ikinci onay şartları."),
    keywords: ["publish", "four eyes", "onay", "approval", "yayımla", "dört göz"],
    managerOnly: true,
  },
  {
    id: "general-assistant",
    section: "asistanlar",
    title: k("Genel asistan"),
    description: k("Sohbetteki varsayılan asistan."),
    keywords: ["general assistant", "sohbet", "chat", "varsayılan", "default"],
    managerOnly: true,
  },
  {
    id: "tam-otonomi",
    section: "gorevler",
    title: k("Tam otonomi"),
    description: k("Görevlerin onaysız yazmasına kurum düzeyinde izin ve acil durdurma."),
    keywords: ["autonomy", "kademe 4", "level", "otonom", "durdur", "stop", "görev", "task"],
  },
  {
    id: "task-sinirlari",
    section: "gorevler",
    title: k("Görev ayarları"),
    description: k("Kademe 3–4 eşikleri, onaysız yazma sınırları, e-posta."),
    keywords: ["task limits", "eşik", "threshold", "kademe", "sınır", "limit", "görev", "task"],
  },
  {
    id: "koruma-kurallari",
    section: "guvenlik",
    title: k("Koruma kuralları"),
    description: k("Kişisel verinin maskelenmesi ya da isteğin engellenmesi (KVKK)."),
    keywords: ["guardrails", "kvkk", "pii", "maskele", "mask", "tckn", "iban", "kişisel veri"],
  },
  {
    id: "internet-erisimi",
    section: "guvenlik",
    title: k("İnternet erişimi"),
    description: k("Kod çalıştırma ve web tarayıcısının çıkabileceği alan adları; izin ya da engel listesi."),
    keywords: ["internet", "alan adı", "domain", "allowlist", "izin listesi", "engel", "block", "tarayıcı", "browser"],
    managerOnly: true,
  },
  {
    id: "kurumsal-giris",
    section: "kurum",
    title: k("Kurumsal giriş (SSO)"),
    description: k("Entra ID, AD FS, Google Workspace ya da Okta ile giriş."),
    keywords: ["sso", "saml", "oidc", "entra", "azure", "okta", "google", "giriş", "login"],
    managerOnly: true,
  },
  {
    id: "kullanicilar",
    section: "kurum",
    title: k("Kullanıcılar"),
    description: k("Davet, rol ve erişim."),
    keywords: ["users", "davet", "invite", "rol", "role", "üye", "member"],
    to: "/kullanicilar",
  },
  {
    id: "onay-istekleri",
    section: "kurum",
    title: k("Onay istekleri"),
    description: k("Dört göz kuralıyla bekleyen değişiklikler."),
    keywords: ["change requests", "approval", "dört göz", "onay"],
    to: "/onaylar",
    managerOnly: true,
  },
  {
    id: "mcp",
    section: "entegrasyon",
    title: k("MCP bağlantıları"),
    description: k("Asistanların kullandığı sistemler (Jira, Confluence, …) ve yazma izinleri."),
    keywords: ["mcp", "connection", "bağlantı", "jira", "confluence", "araç", "tool"],
    to: "/mcp",
    managerOnly: true,
  },
  {
    id: "api-anahtarlari",
    section: "entegrasyon",
    title: k("API anahtarları ve webhook'lar"),
    description: k("Uygulamandan erişim ve olay bildirimleri."),
    keywords: ["api key", "anahtar", "webhook", "token"],
    to: "/anahtarlar",
  },
  {
    id: "web-tarayicisi",
    section: "guvenlik",
    title: k("Web tarayıcısı (asistan)"),
    description: k("Her asistanın Yetenekler adımında açılır; siteler İnternet erişimi kuralıyla."),
    keywords: ["browser", "tarayıcı", "playwright", "web"],
    to: "/asistanlar",
    managerOnly: true,
  },
  {
    id: "kod-calistirma",
    section: "guvenlik",
    title: k("Kod çalıştırma (asistan)"),
    description: k("Her asistanın Yetenekler adımında açılır; internete çıkış İnternet erişimi kuralıyla."),
    keywords: ["code", "sandbox", "kod", "python", "internete çıkabilir"],
    to: "/asistanlar",
    managerOnly: true,
  },
  {
    id: "soru-icgoruleri",
    section: "asistanlar",
    title: k("Soru içgörüleri (asistan)"),
    description: k("Analitik › asistan görünümünde, asistan başına açılır."),
    keywords: ["insights", "analitik", "analytics", "soru", "question"],
    to: "/analitik",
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
