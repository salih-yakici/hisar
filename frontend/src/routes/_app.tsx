import { createFileRoute, redirect } from "@tanstack/react-router"
import { requireSession } from "@/features/auth/guard"
import { AppLayout } from "./-app/app-layout"

export const Route = createFileRoute("/_app")({
  beforeLoad: async ({ context, location }) => {
    const entry = await requireSession(context.queryClient, location.href)
    if (entry.kind !== "app") throw redirect({ to: "/onboarding" })
  },
  component: AppLayout,
})
