import type { ReactNode } from "react"
import { Link, useRouterState } from "@tanstack/react-router"
import { ShieldCheckIcon } from "lucide-react"
import { FabreonMark } from "@/components/shared/fabreon-mark"
import { useTranslation } from "react-i18next"

import { NAV_GROUPS, activeItem, type NavGroup } from "@/app/navigation"
import { BulutparkLogo } from "@/components/shared/bulutpark-logo"
import { LanguageSwitcher } from "@/components/shared/language-switcher"
import { ThemeToggle } from "@/components/shared/theme-toggle"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuBadge,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarRail,
  SidebarTrigger,
} from "@/components/ui/sidebar"

/** Kabuk (DNA › Kabuk): bölümlü kenar çubuğu, yapışkan başlık, geniş içerik alanı. */
export function AppShell({
  children,
  headerEnd,
  tenantName,
  logoUrl,
  permissions,
  groups = NAV_GROUPS,
  homeTo = "/",
  footer,
  badges = {},
}: {
  children: ReactNode
  headerEnd?: ReactNode
  tenantName?: string
  /** Kurum logosu (IKK): varsa logo ve kurum adı önde, altında Fabreon */
  logoUrl?: string
  /** Kişinin izinleri (GET /auth/me); öğe `perm` istiyorsa ona göre. Verilmezse (operatör konsolu) hepsi. */
  permissions?: readonly string[]
  /** Öğe yolu → sayı (ör. bekleyen onay istekleri); 0 ise görünmez */
  badges?: Partial<Record<string, number>>
  /** Operatör konsolu kendi menüsünü verir (ADR-029); varsayılan müşteri portalı */
  groups?: NavGroup[]
  homeTo?: "/" | "/ops/overview" | "/ops/templates"
  footer?: string
}) {
  const pathname = useRouterState({ select: (s) => s.location.pathname })
  const active = activeItem(
    pathname,
    groups.flatMap((g) => g.items)
  )
  const { t } = useTranslation()
  return (
    <SidebarProvider>
      <a
        href="#content"
        className="sr-only z-50 rounded-md bg-background px-3 py-2 focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        {t("İçeriğe atla")}
      </a>
      <Sidebar collapsible="icon">
        <SidebarHeader className="px-3 pt-4 pb-2">
          <Link
            to={homeTo}
            className="flex min-w-0 items-center gap-3 rounded-lg p-1 outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            {logoUrl ? (
              <img
                src={logoUrl}
                alt=""
                className="h-9 max-w-24 shrink-0 object-contain group-data-[collapsible=icon]:w-9"
              />
            ) : (
              <FabreonMark size={36} className="shrink-0 drop-shadow-brand" />
            )}
            <span className="flex min-w-0 flex-col leading-tight group-data-[collapsible=icon]:hidden">
              <span className="truncate text-card-title font-semibold tracking-[-0.02em]">
                {logoUrl ? tenantName : "Fabreon"}
              </span>
              <span className="truncate text-xs text-muted-foreground">
                {logoUrl ? "Fabreon" : (tenantName ?? t("AI-native bulut"))}
              </span>
            </span>
          </Link>
        </SidebarHeader>
        <SidebarContent>
          {groups
            .map((g) => ({
              ...g,
              items: g.items.filter((i) => !i.perm || !permissions || permissions.includes(i.perm)),
            }))
            .filter((g) => g.items.length)
            .map((group) => (
              <SidebarGroup key={group.label}>
                <SidebarGroupLabel>{t(group.label)}</SidebarGroupLabel>
                <SidebarGroupContent>
                  <SidebarMenu>
                    {group.items.map((item) => {
                      const isActive = active?.to === item.to
                      return (
                        <SidebarMenuItem key={item.to}>
                          <SidebarMenuButton
                            asChild
                            isActive={isActive}
                            tooltip={t(item.label)}
                            className="data-[active=true]:font-medium data-[active=true]:text-primary data-[active=true]:[&>svg]:text-primary"
                          >
                            <Link
                              to={item.to}
                              aria-current={isActive ? "page" : undefined}
                              // Sohbet açıkken menüsü aynı sohbete döner; geri tuşu onu iki kez gezmesin (SSD)
                              replace={item.to === "/chat" && pathname === "/chat"}
                            >
                              <item.icon aria-hidden />
                              <span>{t(item.label)}</span>
                            </Link>
                          </SidebarMenuButton>
                          {(badges[item.to] ?? 0) > 0 && (
                            <SidebarMenuBadge aria-label={t("{{count}} bekleyen", { count: badges[item.to] })}>
                              {badges[item.to]}
                            </SidebarMenuBadge>
                          )}
                        </SidebarMenuItem>
                      )
                    })}
                  </SidebarMenu>
                </SidebarGroupContent>
              </SidebarGroup>
            ))}
        </SidebarContent>
        <SidebarFooter className="p-3 group-data-[collapsible=icon]:hidden">
          <div className="flex items-center gap-2 rounded-lg border bg-card px-3 py-2 text-xs text-muted-foreground">
            <ShieldCheckIcon aria-hidden className="size-4 shrink-0 text-success" />
            <span>{footer ?? t("Verin bu veri merkezinden çıkmaz")}</span>
          </div>
          <span className="flex items-center justify-center gap-1.5 pt-1 text-2xs text-muted-foreground">
            {t("Powered by")}
            <BulutparkLogo className="h-2.5 w-auto text-foreground/70" />
          </span>
        </SidebarFooter>
        <SidebarRail />
      </Sidebar>
      {/* min-w-0: uzun kod satırı gibi kırılmayan içerik kabuğu genişletmesin (mobilde sayfa yana kayar) */}
      <SidebarInset className="min-w-0">
        <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center gap-2 border-b bg-background/80 px-4 backdrop-blur-md">
          {/* DNA › Boyutlar: dokunma hedefi mobilde 44px, masaüstünde 36px */}
          <SidebarTrigger aria-label={t("Gezinmeyi aç veya kapat")} className="size-11 md:size-9" />
          {active && <span className="truncate text-sm font-medium">{t(active.label)}</span>}
          <div className="ml-auto flex items-center gap-1">
            <LanguageSwitcher />
            <ThemeToggle />
            {headerEnd}
          </div>
        </header>
        <main id="content" tabIndex={-1} className="flex flex-1 flex-col gap-8 p-4 outline-none sm:p-6 lg:p-8">
          {children}
        </main>
      </SidebarInset>
    </SidebarProvider>
  )
}
