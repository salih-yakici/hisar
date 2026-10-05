import {
  BarChart3Icon,
  BookOpenIcon,
  BotIcon,
  FlaskConicalIcon,
  KeyRoundIcon,
  LayoutDashboardIcon,
  LibraryIcon,
  PlugIcon,
  ShieldCheckIcon,
  UsersIcon,
  type LucideIcon,
} from "lucide-react"

import { k } from "@/lib/i18n"

/** Kenar çubuğu, bölümlere ayrılmış (DNA › Kabuk). Yalnızca çalışan ekranlar görünür (docs/09 › 1.10).
 * Etiketler çeviri anahtarı; gösterirken t(label). */
export interface NavItem {
  to:
    | "/"
    | "/analitik"
    | "/koleksiyonlar"
    | "/asistanlar"
    | "/asistanlar/katalog"
    | "/playground"
    | "/anahtarlar"
    | "/mcp"
    | "/koruma"
    | "/kullanicilar"
  label: string
  icon: LucideIcon
  /** Etkinlik eşlemesi: bu önekle başlayan ama daha özel bir öğeye ait olmayan yollar */
  exact?: boolean
  /** Yalnızca owner/admin görür (arayüz kolaylığı; yetki backend'de) */
  managerOnly?: boolean
}

export interface NavGroup {
  label: string
  items: NavItem[]
}

export const NAV_GROUPS: NavGroup[] = [
  {
    label: k("Genel"),
    items: [
      { to: "/", label: k("Panel"), icon: LayoutDashboardIcon, exact: true },
      { to: "/analitik", label: k("Analitik"), icon: BarChart3Icon, managerOnly: true },
    ],
  },
  { label: k("Bilgi"), items: [{ to: "/koleksiyonlar", label: k("Koleksiyonlar"), icon: LibraryIcon }] },
  {
    label: k("Asistanlar"),
    items: [
      { to: "/asistanlar", label: k("Asistanlar"), icon: BotIcon },
      { to: "/asistanlar/katalog", label: k("Katalog"), icon: BookOpenIcon, exact: true },
      { to: "/playground", label: k("Playground"), icon: FlaskConicalIcon },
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
  { label: k("Kurum"), items: [{ to: "/kullanicilar", label: k("Kullanıcılar"), icon: UsersIcon }] },
]

export const NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items)

/** Etkin öğe: en uzun eşleşen yol kazanır (Katalog, Asistanlar'ı etkin göstermez). */
export function activeItem(pathname: string): NavItem | undefined {
  const matches = NAV_ITEMS.filter((i) =>
    i.exact ? pathname === i.to : pathname === i.to || pathname.startsWith(i.to + "/")
  )
  return matches.sort((a, b) => b.to.length - a.to.length)[0]
}
