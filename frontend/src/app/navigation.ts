import { BotIcon, KeyRoundIcon, LayoutDashboardIcon, LibraryIcon, UsersIcon, type LucideIcon } from "lucide-react"

/** Kenar çubuğu. Yalnızca çalışan ekranlar görünür; kullanım kendi aşamasında eklenir (docs/09). */
export interface NavItem {
  to: "/" | "/koleksiyonlar" | "/asistanlar" | "/anahtarlar" | "/kullanicilar"
  label: string
  icon: LucideIcon
}

export const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Genel bakış", icon: LayoutDashboardIcon },
  { to: "/koleksiyonlar", label: "Koleksiyonlar", icon: LibraryIcon },
  { to: "/asistanlar", label: "Asistanlar", icon: BotIcon },
  { to: "/anahtarlar", label: "API anahtarları", icon: KeyRoundIcon },
  { to: "/kullanicilar", label: "Kullanıcılar", icon: UsersIcon },
]
