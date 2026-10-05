import { Link } from "@tanstack/react-router"
import { ShieldCheckIcon, ShieldOffIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { useGuardrails } from "../hooks/use-guardrails"

/** Asistan formunun "Koruma" adımı: kurum kuralları tüm asistanlarda geçerli, burada özet + bağlantı. */
export function GuardrailSummary() {
  const q = useGuardrails()
  const { t } = useTranslation()
  if (q.isPending) return <LoadingSkeleton rows={2} />
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />
  const g = q.data
  const active = g.entities.filter((e) => e.enabled)
  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-start gap-3 rounded-lg border bg-secondary/40 p-4">
        {g.enabled ? (
          <ShieldCheckIcon aria-hidden className="mt-0.5 size-5 shrink-0 text-success" />
        ) : (
          <ShieldOffIcon aria-hidden className="mt-0.5 size-5 shrink-0 text-muted-foreground" />
        )}
        <div className="flex min-w-0 flex-col gap-2">
          <p className="text-sm font-medium">
            {g.enabled ? t("Kurumunun koruma kuralları bu asistanda da geçerli.") : t("Koruma kuralları kapalı.")}
          </p>
          <p className="text-xs text-muted-foreground">
            {g.enabled
              ? t(
                  "Kişisel veriler modele ulaşmadan işlenir; kurallar kurum genelinde, tüm asistanlar ve API için aynıdır."
                )
              : t("Açtığında kişisel veriler (TCKN, IBAN, telefon…) modele ulaşmadan maskelenir.")}
          </p>
          {g.enabled && (
            <ul className="flex flex-wrap gap-1.5" aria-label={t("Etkin kurallar")}>
              {active.map((e) => (
                <li key={e.slug}>
                  <StatusBadge tone={e.action === "BLOCK" ? "danger" : "neutral"}>{e.label}</StatusBadge>
                </li>
              ))}
              {g.custom.length > 0 && (
                <li>
                  <StatusBadge tone="neutral">{t("+{{count}} kurum kuralı", { count: g.custom.length })}</StatusBadge>
                </li>
              )}
            </ul>
          )}
        </div>
      </div>
      <Button asChild variant="outline" className="self-start">
        <Link to="/koruma">{t("Koruma kurallarını yönet")}</Link>
      </Button>
    </div>
  )
}
