import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { Skeleton } from "@/components/ui/skeleton"
import { formatNumber } from "@/lib/format"
import { useApiKeys } from "../hooks/use-api-keys"
import { useFormatSpend } from "@/lib/currency-provider"

/** Genel bakış kartı: anahtar sayısı ve toplam harcama (LiteLLM, USD). */
export function KeysSummary() {
  const keys = useApiKeys()
  const { t } = useTranslation()
  const formatSpend = useFormatSpend()
  return (
    <section aria-labelledby="key-summary-title" className="flex flex-col gap-3 rounded-lg border bg-card p-5">
      <div className="flex items-center justify-between gap-4">
        <h2 id="key-summary-title" className="text-card-title font-medium">
          {t("API anahtarları")}
        </h2>
        <Link to="/api-keys" className="text-label text-primary underline-offset-4 hover:underline">
          {t("Anahtarları yönet")}
        </Link>
      </div>
      {keys.isPending ? (
        <Skeleton className="h-12 w-full rounded-md" />
      ) : keys.isError ? (
        <ErrorState error={keys.error} onRetry={() => keys.refetch()} />
      ) : (
        <dl className="grid grid-cols-2 gap-4">
          <div>
            <dt className="text-xs text-muted-foreground">{t("Etkin anahtar")}</dt>
            <dd className="text-2xl leading-[1.3] tabular-nums">
              {formatNumber(keys.data.filter((k) => k.status === "active").length)}
            </dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">{t("Toplam harcama")}</dt>
            <dd className="text-2xl leading-[1.3] tabular-nums">
              {formatSpend(keys.data.reduce((sum, k) => sum + k.spend, 0))}
            </dd>
          </div>
        </dl>
      )}
    </section>
  )
}
