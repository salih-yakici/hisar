import { createFileRoute, redirect } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { AuthCard, AuthLayout } from "@/app/auth-layout"
import { meQueryOptions } from "@/features/auth/api"
import { LoginForm } from "@/features/auth/components/login-form"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { loginUrl, safeNext } from "@/lib/auth-urls"
import { AuthHeading } from "@/components/shared/auth-heading"

const searchSchema = z.object({ next: z.string().optional().catch(undefined) })

/** Oturum aç (YT1, ADR-092): önce e-posta; kurum bulunur ve giriş kurumun realm'inde sürer. */
export const Route = createFileRoute("/login")({
  validateSearch: searchSchema,
  beforeLoad: async ({ context }) => {
    const signedIn = await context.queryClient.fetchQuery(meQueryOptions).then(
      () => true,
      () => false
    )
    if (signedIn) throw redirect({ to: "/" })
  },
  component: LoginRoute,
})

function LoginRoute() {
  const { t } = useTranslation()
  const next = safeNext(Route.useSearch().next)
  useDocumentTitle(t("Oturum aç"))
  return (
    <AuthLayout>
      <AuthCard>
        <div className="flex flex-col gap-2">
          <AuthHeading>{t("Oturum aç")}</AuthHeading>
          <p className="text-muted-foreground">{t("Fabreon hesabına kurum e-postanla gir.")}</p>
        </div>
        <LoginForm next={next} />
        <p className="text-sm text-muted-foreground">
          {t("Kurumun henüz Fabreon'da değil mi?")}{" "}
          <a href={loginUrl(next, true)} className="font-medium text-foreground underline underline-offset-4">
            {t("Başvur")}
          </a>
        </p>
      </AuthCard>
    </AuthLayout>
  )
}
