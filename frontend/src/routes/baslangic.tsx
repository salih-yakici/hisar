import { createFileRoute, redirect } from "@tanstack/react-router"

import { AuthLayout } from "@/app/auth-layout"
import { EntryPage } from "@/features/auth/components/entry-page"
import { UserMenu } from "@/features/auth/components/user-menu"
import { requireSession } from "@/features/auth/guard"

export const Route = createFileRoute("/baslangic")({
  beforeLoad: async ({ context, location }) => {
    const entry = await requireSession(context.queryClient, location.href)
    if (entry.kind === "app") throw redirect({ to: "/" })
  },
  component: () => (
    <AuthLayout headerEnd={<UserMenu />}>
      <EntryPage />
    </AuthLayout>
  ),
})
