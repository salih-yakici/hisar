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

/** Kenar çubuğu, bölümlere ayrılmış (DNA › Kabuk). Yalnızca çalışan ekranlar görünür (docs/09 › 1.10). */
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
    label: "Genel",
    items: [
      { to: "/", label: "Panel", icon: LayoutDashboardIcon, exact: true },
      { to: "/analitik", label: "Analitik", icon: BarChart3Icon, managerOnly: true },
    ],
  },
  { label: "Bilgi", items: [{ to: "/koleksiyonlar", label: "Koleksiyonlar", icon: LibraryIcon }] },
  {
    label: "Asistanlar",
    items: [
      { to: "/asistanlar", label: "Asistanlar", icon: BotIcon },
      { to: "/asistanlar/katalog", label: "Katalog", icon: BookOpenIcon, exact: true },
      { to: "/playground", label: "Playground", icon: FlaskConicalIcon },
    ],
  },
  {
    label: "Entegrasyon",
    items: [
      { to: "/mcp", label: "MCP", icon: PlugIcon, managerOnly: true },
      { to: "/anahtarlar", label: "API anahtarları", icon: KeyRoundIcon },
    ],
  },
  { label: "Güvenlik", items: [{ to: "/koruma", label: "Koruma kuralları", icon: ShieldCheckIcon }] },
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
