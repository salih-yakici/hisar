import { createFileRoute, redirect } from "@tanstack/react-router"
import { z } from "zod"

import { AuthLayout } from "@/app/auth-layout"
import { Button } from "@/components/ui/button"
import { meQueryOptions } from "@/features/auth/api"
import { WelcomePage } from "@/features/auth/components/welcome-page"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { loginUrl, safeNext } from "@/lib/auth-urls"

/** ?next= girişten sonra dönülecek uygulama içi yol (korumalı sayfadan gelindiyse). */
const searchSchema = z.object({ next: z.string().optional().catch(undefined) })

export const Route = createFileRoute("/hos-geldin")({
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
  useDocumentTitle("Hoş geldin")
  const next = safeNext(Route.useSearch().next)
  return (
    <AuthLayout
      wide
      headerEnd={
        <Button asChild variant="ghost" size="sm">
          <a href={loginUrl(next)}>Giriş yap</a>
        </Button>
      }
    >
      <WelcomePage next={next} />
    </AuthLayout>
  )
}
