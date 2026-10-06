import { Outlet, createRootRouteWithContext, redirect } from "@tanstack/react-router"
import type { QueryClient } from "@tanstack/react-query"

import { RouteError, RouteNotFound } from "@/components/shared/route-states"
import { TooltipProvider } from "@/components/ui/tooltip"
import { Toaster } from "@/components/ui/sonner"
import { isOpsHost } from "@/lib/ops-host"

export interface RouterContext {
  queryClient: QueryClient
}

export const Route = createRootRouteWithContext<RouterContext>()({
  // Operatör ana makinesinde (ADR-029) müşteri ekranları yok: her yol konsola
  beforeLoad: ({ location }) => {
    if (isOpsHost() && !location.pathname.startsWith("/yonetim")) throw redirect({ to: "/yonetim/basvurular" })
  },
  errorComponent: RouteError,
  notFoundComponent: RouteNotFound,
  component: () => (
    <TooltipProvider delayDuration={300}>
      <Outlet />
      <Toaster position="bottom-right" />
    </TooltipProvider>
  ),
})
