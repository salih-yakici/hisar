import { Link, useRouter, type ErrorComponentProps } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { Button } from "@/components/ui/button"
import { AuthHeading } from "@/components/shared/auth-heading"

/** Rota düzeyi hata ekranı: router'ın İngilizce varsayılanı yerine (docs/10 kural 3). */
export function RouteError({ error, reset }: ErrorComponentProps) {
  const router = useRouter()
  const { t } = useTranslation()
  // Yalnızca hata sınırını sıfırlamak yetmez: rota yeniden yüklenip veri tekrar istenmeli
  const retry = () => {
    reset()
    void router.invalidate()
  }
  return (
    <main id="content" className="mx-auto flex w-full max-w-lg flex-col gap-4 px-4 py-12 sm:px-6">
      <AuthHeading>{t("Sayfa yüklenemedi")}</AuthHeading>
      <ErrorState error={error} onRetry={retry} />
    </main>
  )
}

export function RouteNotFound() {
  const { t } = useTranslation()
  return (
    <main id="content" className="mx-auto flex w-full max-w-lg flex-col gap-4 px-4 py-12 sm:px-6">
      <AuthHeading>{t("Sayfa bulunamadı")}</AuthHeading>
      <p className="text-muted-foreground">{t("Aradığın sayfa taşınmış ya da hiç olmamış olabilir.")}</p>
      <div>
        <Button asChild>
          <Link to="/">{t("Panele dön")}</Link>
        </Button>
      </div>
    </main>
  )
}
