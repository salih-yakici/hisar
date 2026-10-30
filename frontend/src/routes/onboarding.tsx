import { createFileRoute, redirect } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { AuthLayout } from "@/app/auth-layout"
import { EntryPage } from "@/features/auth/components/entry-page"
import { UserMenu } from "@/features/auth/components/user-menu"
import { requireSession } from "@/features/auth/guard"
import { useDocumentTitle } from "@/hooks/use-document-title"

export const Route = createFileRoute("/onboarding")({
  beforeLoad: async ({ context, location }) => {
    const entry = await requireSession(context.queryClient, location.href)
    if (entry.kind === "app") throw redirect({ to: "/" })
  },
  component: StartPage,
})

function StartPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Başlangıç"))
  return (
    <AuthLayout headerEnd={<UserMenu />}>
      <EntryPage />
    </AuthLayout>
  )
}
