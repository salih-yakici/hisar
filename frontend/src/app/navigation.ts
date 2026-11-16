import {
  ActivityIcon,
  GaugeIcon,
  BarChart3Icon,
  BookOpenIcon,
  BotIcon,
  CheckCheckIcon,
  Building2Icon,
  FlaskConicalIcon,
  InboxIcon,
  KeyRoundIcon,
  LogInIcon,
  LayoutDashboardIcon,
  LayoutTemplateIcon,
  LibraryIcon,
  MessageCircleMoreIcon,
  MessageSquareIcon,
  PlugIcon,
  SpellCheckIcon,
  TagIcon,
  SettingsIcon,
  ShieldCheckIcon,
  SparklesIcon,
  UsersIcon,
  WrenchIcon,
  type LucideIcon,
  AlarmClockIcon,
  AudioLinesIcon,
  BookAIcon,
  SpeechIcon,
  ScanSearchIcon,
  FilesIcon,
} from "lucide-react"

import { k } from "@/lib/i18n"

/** Kenar çubuğu, bölümlere ayrılmış (DNA › Kabuk). Yalnızca çalışan ekranlar görünür (docs/09 › 1.10).
 * Etiketler çeviri anahtarı; gösterirken t(label). */
export interface NavItem {
  to:
    | "/"
    | "/chat"
    | "/analytics"
    | "/collections"
    | "/assistants"
    | "/assistants/catalog"
    | "/skills"
    | "/playground"
    | "/tasks"
    | "/voice"
    | "/voice/lexicon"
    | "/voice/library"
    | "/voice/detect"
    | "/voice/batches"
    | "/api-keys"
    | "/mcp"
    | "/users"
    | "/approvals"
    | "/guardrails"
    | "/settings"
    | "/ops/overview"
    | "/ops/sso"
    | "/ops/applications"
    | "/ops/tenants"
    | "/ops/assistant-health"
    | "/ops/prices"
    | "/ops/mcp"
    | "/ops/tools"
    | "/ops/templates"
    | "/ops/voice-lexicon"
    | "/ops/wait-phrases"
  label: string
  icon: LucideIcon
  /** Etkinlik eşlemesi: bu önekle başlayan ama daha özel bir öğeye ait olmayan yollar */
  exact?: boolean
  /** Yalnızca owner/admin görür (arayüz kolaylığı; yetki backend'de) */
  managerOnly?: boolean
  /** Operatör konsolu: katalog editörü (catalog-editor) de görür; öteki öğeler yalnızca platform-operator (SK) */
  catalogEditor?: boolean
}

export interface NavGroup {
  label: string
  items: NavItem[]
}

export const NAV_GROUPS: NavGroup[] = [
  {
    label: k("Genel"),
    items: [
      { to: "/chat", label: k("Sohbet"), icon: MessageSquareIcon },
      { to: "/", label: k("Panel"), icon: LayoutDashboardIcon, exact: true, managerOnly: true },
      { to: "/analytics", label: k("Analitik"), icon: BarChart3Icon, managerOnly: true },
    ],
  },
  { label: k("Bilgi"), items: [{ to: "/collections", label: k("Koleksiyonlar"), icon: LibraryIcon }] },
  {
    label: k("Asistanlar"),
    items: [
      { to: "/assistants", label: k("Asistanlar"), icon: BotIcon },
      { to: "/assistants/catalog", label: k("Katalog"), icon: BookOpenIcon, exact: true },
      { to: "/skills", label: k("Skill'ler"), icon: SparklesIcon, managerOnly: true },
      { to: "/playground", label: k("Playground"), icon: FlaskConicalIcon, managerOnly: true },
      { to: "/tasks", label: k("Görevler"), icon: AlarmClockIcon },
    ],
  },
  {
    label: k("Ses"),
    items: [
      { to: "/voice", label: k("Ses Stüdyosu"), icon: AudioLinesIcon, exact: true },
      { to: "/voice/library", label: k("Kütüphane"), icon: SpeechIcon },
      { to: "/voice/batches", label: k("Toplu"), icon: FilesIcon },
      { to: "/voice/lexicon", label: k("Sözlük"), icon: BookAIcon },
      { to: "/voice/detect", label: k("Doğrulama"), icon: ScanSearchIcon },
    ],
  },
  {
    label: k("Entegrasyon"),
    items: [
      { to: "/mcp", label: k("MCP"), icon: PlugIcon, managerOnly: true },
      { to: "/api-keys", label: k("API anahtarları"), icon: KeyRoundIcon },
    ],
  },
  {
    label: k("Kurum"),
    items: [
      { to: "/users", label: k("Kullanıcılar"), icon: UsersIcon },
      { to: "/approvals", label: k("Onay istekleri"), icon: CheckCheckIcon, managerOnly: true },
      // Koruma ana özellik: kişisel veri kuralları ve internet erişimi ayrı sayfada (ayarlardan çıktı)
      { to: "/guardrails", label: k("Koruma"), icon: ShieldCheckIcon },
      // MA: kurumun ayarları tek sayfada (kurumsal giriş, asistan ve görev ayarları)
      { to: "/settings", label: k("Ayarlar"), icon: SettingsIcon },
    ],
  },
]

export const NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items)

/** Operatör konsolu (ADR-029): yalnızca ops ana makinesinde, ayrı oturum. */
export const OPS_NAV_GROUPS: NavGroup[] = [
  { label: k("Genel"), items: [{ to: "/ops/overview", label: k("Kokpit"), icon: GaugeIcon }] },
  {
    label: k("Onaylar"),
    items: [
      { to: "/ops/applications", label: k("Başvurular"), icon: InboxIcon },
      { to: "/ops/mcp", label: k("MCP onayları"), icon: PlugIcon },
      { to: "/ops/sso", label: k("SSO onayları"), icon: LogInIcon },
    ],
  },
  { label: k("Kurumlar"), items: [{ to: "/ops/tenants", label: k("Kurumlar"), icon: Building2Icon }] },
  {
    label: k("İzleme"),
    items: [
      { to: "/ops/assistant-health", label: k("Asistan sağlığı"), icon: ActivityIcon },
      { to: "/ops/tools", label: k("Araçlar"), icon: WrenchIcon },
    ],
  },
  {
    label: k("Katalog"),
    items: [
      { to: "/ops/templates", label: k("Şablonlar"), icon: LayoutTemplateIcon, catalogEditor: true },
      { to: "/ops/wait-phrases", label: k("Bekleme ifadeleri"), icon: MessageCircleMoreIcon, catalogEditor: true },
      { to: "/ops/prices", label: k("Fiyatlar"), icon: TagIcon },
    ],
  },
  {
    label: k("Ses"),
    items: [{ to: "/ops/voice-lexicon", label: k("Merkezi sözlük"), icon: SpellCheckIcon, catalogEditor: true }],
  },
]

/** Etkin öğe: en uzun eşleşen yol kazanır (Katalog, Asistanlar'ı etkin göstermez). */
export function activeItem(pathname: string, items: NavItem[] = NAV_ITEMS): NavItem | undefined {
  const matches = items.filter((i) =>
    i.exact ? pathname === i.to : pathname === i.to || pathname.startsWith(i.to + "/")
  )
  return matches.sort((a, b) => b.to.length - a.to.length)[0]
}
