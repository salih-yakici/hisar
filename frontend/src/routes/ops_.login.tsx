import { createFileRoute, notFound } from "@tanstack/react-router"
import { KeyRoundIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AuthCard, AuthLayout } from "@/app/auth-layout"
import { Button } from "@/components/ui/button"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { opsLoginUrl } from "@/features/ops/api"
import { messageForCode } from "@/lib/errors"
import { isOpsHost } from "@/lib/ops-host"
import { InlineError } from "@/components/shared/inline-error"
import { AuthHeading } from "@/components/shared/auth-heading"
import { z } from "zod"

/** Operatör girişi (ADR-029): hisar-ops realm'i, her seferinde parola + doğrulama kodu. Hata kodu ?error= ile
 * geri dönüşten gelir (rol yok, ikinci etken yok). */
export const Route = createFileRoute("/ops_/login")({
  validateSearch: z.object({
    error: z
      .string()
      .regex(/^[a-z_]{1,40}$/)
      .optional()
      .catch(undefined),
  }),
  beforeLoad: () => {
    if (!isOpsHost()) throw notFound()
  },
  component: OpsLoginPage,
})

function OpsLoginPage() {
  const { t } = useTranslation()
  const { error } = Route.useSearch()
  useDocumentTitle(t("Operatör girişi"))
  return (
    <AuthLayout>
      <AuthCard>
        <div className="flex flex-col gap-2">
          <AuthHeading>{t("Operatör girişi")}</AuthHeading>
          <p className="text-muted-foreground">
            {t("Fabreon operatör konsolu. Giriş her seferinde parola ve doğrulama uygulamasındaki kodu ister.")}
          </p>
        </div>
        {error && (
          <InlineError className="rounded-lg border border-destructive/30 bg-destructive/10 p-4 text-sm text-foreground">
            {messageForCode(error)}
          </InlineError>
        )}
        <Button asChild size="lg" className="self-start">
          <a href={opsLoginUrl()}>
            <KeyRoundIcon aria-hidden />
            {t("Giriş yap")}
          </a>
        </Button>
        <p className="text-sm text-muted-foreground">
          {t("Hesabın yoksa platform yöneticisinden operatör hesabı iste (make kc-operator).")}
        </p>
      </AuthCard>
    </AuthLayout>
  )
}
