import { Outlet, createFileRoute } from "@tanstack/react-router"

import { AppShell } from "@/app/app-shell"

// Kimlik koruması ve /auth/me yönlendirmesi 1.2.2'de buraya gelir (beforeLoad).
export const Route = createFileRoute("/_app")({
  component: () => (
    <AppShell>
      <Outlet />
    </AppShell>
  ),
})
