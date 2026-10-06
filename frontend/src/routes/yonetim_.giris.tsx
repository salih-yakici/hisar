import { createFileRoute, notFound } from "@tanstack/react-router"
import { KeyRoundIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { AuthLayout } from "@/app/auth-layout"
import { Button } from "@/components/ui/button"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { opsLoginUrl } from "@/features/ops/api"
import { messageForCode } from "@/lib/errors"
import { isOpsHost } from "@/lib/ops-host"

/** Operatör girişi (ADR-029): hisar-ops realm'i, her seferinde parola + doğrulama kodu. Hata kodu ?hata= ile
 * geri dönüşten gelir (rol yok, ikinci etken yok). */
export const Route = createFileRoute("/yonetim_/giris")({
  validateSearch: (s: Record<string, unknown>): { hata?: string } => ({
    hata: typeof s.hata === "string" && /^[a-z_]{1,40}$/.test(s.hata) ? s.hata : undefined,
  }),
  beforeLoad: () => {
    if (!isOpsHost()) throw notFound()
  },
  component: OpsLoginPage,
})

function OpsLoginPage() {
  const { t } = useTranslation()
  const { hata } = Route.useSearch()
  useDocumentTitle(t("Operatör girişi"))
  return (
    <AuthLayout>
      <div className="flex flex-col gap-2">
        <h1 className="text-2xl font-semibold tracking-tight">{t("Operatör girişi")}</h1>
        <p className="text-muted-foreground">
          {t("Hisar operatör konsolu. Giriş her seferinde parola ve doğrulama uygulamasındaki kodu ister.")}
        </p>
      </div>
      {hata && (
        <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 p-4 text-sm">
          {messageForCode(hata)}
        </p>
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
    </AuthLayout>
  )
}
