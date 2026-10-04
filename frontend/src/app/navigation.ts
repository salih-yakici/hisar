import {
  BookOpenIcon,
  BotIcon,
  KeyRoundIcon,
  LayoutDashboardIcon,
  LibraryIcon,
  UsersIcon,
  type LucideIcon,
} from "lucide-react"

/** Kenar çubuğu, bölümlere ayrılmış (DNA › Kabuk). Yalnızca çalışan ekranlar görünür; Analitik,
 * Playground, MCP ve Koruma kuralları kendi adımlarında eklenir (docs/09 › 1.10). */
export interface NavItem {
  to: "/" | "/koleksiyonlar" | "/asistanlar" | "/asistanlar/katalog" | "/anahtarlar" | "/kullanicilar"
  label: string
  icon: LucideIcon
  /** Etkinlik eşlemesi: bu önekle başlayan ama daha özel bir öğeye ait olmayan yollar */
  exact?: boolean
}

export interface NavGroup {
  label: string
  items: NavItem[]
}

export const NAV_GROUPS: NavGroup[] = [
  { label: "Genel", items: [{ to: "/", label: "Panel", icon: LayoutDashboardIcon, exact: true }] },
  { label: "Bilgi", items: [{ to: "/koleksiyonlar", label: "Koleksiyonlar", icon: LibraryIcon }] },
  {
    label: "Asistanlar",
    items: [
      { to: "/asistanlar", label: "Asistanlar", icon: BotIcon },
      { to: "/asistanlar/katalog", label: "Katalog", icon: BookOpenIcon, exact: true },
    ],
  },
  { label: "Entegrasyon", items: [{ to: "/anahtarlar", label: "API anahtarları", icon: KeyRoundIcon }] },
  { label: "Kurum", items: [{ to: "/kullanicilar", label: "Kullanıcılar", icon: UsersIcon }] },
]

export const NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((g) => g.items)

/** Etkin öğe: en uzun eşleşen yol kazanır (Katalog, Asistanlar'ı etkin göstermez). */
export function activeItem(pathname: string): NavItem | undefined {
  const matches = NAV_ITEMS.filter((i) =>
    i.exact ? pathname === i.to : pathname === i.to || pathname.startsWith(i.to + "/")
  )
  return matches.sort((a, b) => b.to.length - a.to.length)[0]
}
