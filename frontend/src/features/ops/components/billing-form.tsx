import { zodResolver } from "@hookform/resolvers/zod"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { useCurrency, useFormatSpend } from "@/lib/currency"
import { errorMessage } from "@/lib/errors"
import { useSetBilling } from "../hooks"
import { billingSchema, discountOf, toBillingBody, type BillingInput } from "../schemas"
import type { OpsTenant } from "../types"

/** Kurum fiyatı ve aylık bütçe (ADR-030): kurum fiyatı = liste × (1 − indirim); bütçe takvim ayı, kurum fiyatıyla.
 * Kaydedince LiteLLM takım bütçesi liste birimine çevrilerek yazılır; aşılınca kurumun çağrıları durur. */
export function BillingForm({ tenant, monthSpend }: { tenant: OpsTenant; monthSpend: number }) {
  const { t } = useTranslation()
  const currency = useCurrency()
  const formatSpend = useFormatSpend()
  const save = useSetBilling()
  const form = useForm<BillingInput>({
    resolver: zodResolver(billingSchema),
    values: {
      discount: String(discountOf(tenant.price_factor)),
      budget: tenant.monthly_budget == null ? "" : String(tenant.monthly_budget),
    },
  })
  const { errors, isDirty } = form.formState
  const submit = form.handleSubmit((v) =>
    save.mutate(
      { slug: tenant.slug, body: toBillingBody(v) },
      { onSuccess: () => toast.success(t("{{name}} için fiyat ve bütçe kaydedildi.", { name: tenant.name })) }
    )
  )
  return (
    <section aria-labelledby="price-title" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="price-title" className="text-base font-semibold">
          {t("Fiyat ve bütçe")}
        </h2>
        <span className="text-[13px] text-muted-foreground tabular-nums">
          {tenant.monthly_budget == null
            ? t("Bu ay {{spent}} · bütçe sınırsız", { spent: formatSpend(monthSpend) })
            : t("Bu ay {{spent}} / {{budget}}", {
                spent: formatSpend(monthSpend),
                budget: formatSpend(tenant.monthly_budget),
              })}
        </span>
      </div>
      <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField
            id="ops-discount"
            label={t("Liste fiyatına indirim (%)")}
            error={errors.discount?.message}
            help={t("0: liste fiyatı. Negatif değer liste üstü fiyat demek.")}
          >
            {(aria) => <Input id="ops-discount" inputMode="decimal" {...aria} {...form.register("discount")} />}
          </FormField>
          <FormField
            id="ops-budget"
            label={t("Aylık bütçe ({{currency}})", { currency })}
            error={errors.budget?.message}
            help={t("Boş: sınırsız. Takvim ayı; aşılınca kurumun model çağrıları ay sonuna kadar durur.")}
          >
            {(aria) => <Input id="ops-budget" inputMode="decimal" {...aria} {...form.register("budget")} />}
          </FormField>
        </div>
        {save.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(save.error)}
          </p>
        )}
        <div>
          <Button type="submit" disabled={save.isPending || !isDirty}>
            {save.isPending ? t("Kaydediliyor…") : t("Kaydet")}
          </Button>
        </div>
      </form>
    </section>
  )
}
