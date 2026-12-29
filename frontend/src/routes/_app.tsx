import { createFileRoute, redirect } from "@tanstack/react-router"
import { requireSession } from "@/features/auth/guard"
import { AppLayout } from "./-app/app-layout"
import { setupPending } from "./-setup/access"

export const Route = createFileRoute("/_app")({
  beforeLoad: async ({ context, location }) => {
    const entry = await requireSession(context.queryClient, location.href)
    if (entry.kind !== "app") throw redirect({ to: "/onboarding" })
    // Kurumun ilk kurulumu bitmeden portal kurulum ekranındadır (IKK; ekran akışı, yetki sınırı değil)
    if (await setupPending(context.queryClient)) throw redirect({ to: "/setup", replace: true })
  },
  component: AppLayout,
})
