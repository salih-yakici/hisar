import { createFileRoute, redirect } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { meQueryOptions } from "@/features/auth/api"
import { LandingPage } from "@/features/landing/components/landing-page"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { safeNext } from "@/lib/auth-urls"

/** ?next= girişten sonra dönülecek uygulama içi yol (korumalı sayfadan gelindiyse). */
const searchSchema = z.object({ next: z.string().optional().catch(undefined) })

export const Route = createFileRoute("/welcome")({
  validateSearch: searchSchema,
  beforeLoad: async ({ context }) => {
    // Oturumu olan karşılama sayfasında kalmaz; 401 veya ağ hatasında sayfa gösterilir
    const signedIn = await context.queryClient.fetchQuery(meQueryOptions).then(
      () => true,
      () => false
    )
    if (signedIn) throw redirect({ to: "/" })
  },
  component: WelcomeRoute,
})

function WelcomeRoute() {
  const { t } = useTranslation()
  useDocumentTitle(t("Silikondan otonom agent'a, Türkiye'de"), "Fabreon")
  return <LandingPage next={safeNext(Route.useSearch().next)} />
}
