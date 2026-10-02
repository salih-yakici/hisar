import type { ReactNode } from "react"
import { Link, useRouterState } from "@tanstack/react-router"

import { NAV_ITEMS } from "@/app/navigation"
import { ThemeToggle } from "@/components/shared/theme-toggle"
import {
  Sidebar,
  SidebarContent,
  SidebarGroup,
  SidebarGroupContent,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarTrigger,
} from "@/components/ui/sidebar"

/** Kabuk: kenar çubuğu 240/56px, başlık çubuğu 56px (DNA › Boyutlar). */
export function AppShell({ children, headerEnd }: { children: ReactNode; headerEnd?: ReactNode }) {
  const pathname = useRouterState({ select: (s) => s.location.pathname })
  return (
    <SidebarProvider>
      <a
        href="#icerik"
        className="sr-only z-50 rounded-md bg-background px-3 py-2 focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
      >
        İçeriğe atla
      </a>
      <Sidebar collapsible="icon">
        <SidebarHeader className="h-14 justify-center px-4">
          <span className="truncate text-[15px] font-medium group-data-[collapsible=icon]:hidden">Hisar</span>
        </SidebarHeader>
        <SidebarContent>
          <SidebarGroup>
            <SidebarGroupContent>
              <SidebarMenu>
                {NAV_ITEMS.map((item) => {
                  const active = item.to === "/" ? pathname === "/" : pathname.startsWith(item.to)
                  return (
                    <SidebarMenuItem key={item.to}>
                      {/* DNA: vurgu rengi aktif gezinme öğesinde (seyrek kullanım) */}
                      <SidebarMenuButton
                        asChild
                        isActive={active}
                        tooltip={item.label}
                        className="data-[active=true]:text-primary data-[active=true]:[&>svg]:text-primary"
                      >
                        <Link to={item.to} aria-current={active ? "page" : undefined}>
                          <item.icon aria-hidden />
                          <span>{item.label}</span>
                        </Link>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  )
                })}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        </SidebarContent>
      </Sidebar>
      <SidebarInset>
        <header className="flex h-14 shrink-0 items-center gap-2 border-b bg-card px-4">
          {/* DNA › Boyutlar: dokunma hedefi mobilde 44px, masaüstünde 36px */}
          <SidebarTrigger aria-label="Gezinmeyi aç veya kapat" className="size-11 md:size-9" />
          <div className="ml-auto flex items-center gap-1">
            <ThemeToggle />
            {headerEnd}
          </div>
        </header>
        <main id="icerik" tabIndex={-1} className="flex flex-1 flex-col gap-8 p-6 outline-none">
          {children}
        </main>
      </SidebarInset>
    </SidebarProvider>
  )
}
