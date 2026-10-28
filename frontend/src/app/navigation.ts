import {
  ActivityIcon,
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
  MessageSquareIcon,
  PlugIcon,
  TagIcon,
  ShieldCheckIcon,
  SparklesIcon,
  UsersIcon,
  WrenchIcon,
  type LucideIcon,
  AlarmClockIcon,
} from "lucide-react"

import { k } from "@/lib/i18n"

/** Kenar çubuğu, bölümlere ayrılmış (DNA › Kabuk). Yalnızca çalışan ekranlar görünür (docs/09 › 1.10).
 * Etiketler çeviri anahtarı; gösterirken t(label). */
export interface NavItem {
  to:
    | "/"
    | "/sohbet"
    | "/analitik"
    | "/koleksiyonlar"
    | "/asistanlar"
    | "/asistanlar/katalog"
    | "/skiller"
    | "/playground"
    | "/gorevler"
    | "/anahtarlar"
    | "/mcp"
    | "/koruma"
    | "/kullanicilar"
    | "/kurumsal-giris"
    | "/onaylar"
    | "/yonetim/sso"
    | "/yonetim/basvurular"
    | "/yonetim/kurumlar"
    | "/yonetim/asistan-sagligi"
    | "/yonetim/fiyatlar"
    | "/yonetim/mcp"
    | "/yonetim/araclar"
    | "/yonetim/sablonlar"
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
      { to: "/sohbet", label: k("Sohbet"), icon: MessageSquareIcon },
      { to: "/", label: k("Panel"), icon: LayoutDashboardIcon, exact: true, managerOnly: true },
      { to: "/analitik", label: k("Analitik"), icon: BarChart3Icon, managerOnly: true },
    ],
  },
  { label: k("Bilgi"), items: [{ to: "/koleksiyonlar", label: k("Koleksiyonlar"), icon: LibraryIcon }] },
  {
    label: k("Asistanlar"),
    items: [
      { to: "/asistanlar", label: k("Asistanlar"), icon: BotIcon },
      { to: "/asistanlar/katalog", label: k("Katalog"), icon: BookOpenIcon, exact: true },
      { to: "/skiller", label: k("Skill'ler"), icon: SparklesIcon, managerOnly: true },
      { to: "/playground", label: k("Playground"), icon: FlaskConicalIcon, managerOnly: true },
      { to: "/gorevler", label: k("Görevler"), icon: AlarmClockIcon },
    ],
  },
  {
    label: k("Entegrasyon"),
    items: [
      { to: "/mcp", label: k("MCP"), icon: PlugIcon, managerOnly: true },
      { to: "/anahtarlar", label: k("API anahtarları"), icon: KeyRoundIcon },
    ],
  },
  { label: k("Güvenlik"), items: [{ to: "/koruma", label: k("Koruma kuralları"), icon: ShieldCheckIcon }] },
  {
    label: k("Kurum"),
    items: [
      { to: "/kullanicilar", label: k("Kullanıcılar"), icon: UsersIcon },
      { to: "/kurumsal-giris", label: k("Kurumsal giriş"), icon: LogInIcon, managerOnly: true },
      { to: "/onaylar", label: k("Onay istekleri"), icon: CheckCheckIcon, managerOnly: true },
    ],
  },
]

export const NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items)

/** Operatör konsolu (ADR-029): yalnızca ops ana makinesinde, ayrı oturum. */
export const OPS_NAV_GROUPS: NavGroup[] = [
  {
    label: k("Operatör"),
    items: [
      { to: "/yonetim/basvurular", label: k("Başvurular"), icon: InboxIcon },
      { to: "/yonetim/kurumlar", label: k("Kurumlar"), icon: Building2Icon },
      { to: "/yonetim/asistan-sagligi", label: k("Asistan sağlığı"), icon: ActivityIcon },
      { to: "/yonetim/fiyatlar", label: k("Fiyatlar"), icon: TagIcon },
      { to: "/yonetim/mcp", label: k("MCP onayları"), icon: PlugIcon },
      { to: "/yonetim/sso", label: k("SSO onayları"), icon: LogInIcon },
      { to: "/yonetim/sablonlar", label: k("Şablonlar"), icon: LayoutTemplateIcon, catalogEditor: true },
      { to: "/yonetim/araclar", label: k("Araçlar"), icon: WrenchIcon },
    ],
  },
]

/** Etkin öğe: en uzun eşleşen yol kazanır (Katalog, Asistanlar'ı etkin göstermez). */
export function activeItem(pathname: string, items: NavItem[] = NAV_ITEMS): NavItem | undefined {
  const matches = items.filter((i) =>
    i.exact ? pathname === i.to : pathname === i.to || pathname.startsWith(i.to + "/")
  )
  return matches.sort((a, b) => b.to.length - a.to.length)[0]
}
