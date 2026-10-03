import { KeyRoundIcon, LayoutDashboardIcon, LibraryIcon, UsersIcon, type LucideIcon } from "lucide-react"

/** Kenar çubuğu. Yalnızca çalışan ekranlar görünür; katalog, asistan, kullanım
 * kendi aşamalarında eklenir (docs/09). */
export interface NavItem {
  to: "/" | "/koleksiyonlar" | "/anahtarlar" | "/kullanicilar"
  label: string
  icon: LucideIcon
}

export const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Genel bakış", icon: LayoutDashboardIcon },
  { to: "/koleksiyonlar", label: "Koleksiyonlar", icon: LibraryIcon },
  { to: "/anahtarlar", label: "API anahtarları", icon: KeyRoundIcon },
  { to: "/kullanicilar", label: "Kullanıcılar", icon: UsersIcon },
]
