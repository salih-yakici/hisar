/** Operatör konsolu › Modeller › Koruma modeli (KS T3 / K2): platform geneli yargıç modeli; kayıtlı ve açık sohbet
 * modellerinden biri ya da Kapalı (yalnızca kural katmanı). Değişiklik en geç 30 sn içinde tüm kurumlarda geçerli.
 * Servis ya da model sağlıksızsa uyarı şeridi (Koruma sayfasıyla ortak). */
import { useMemo } from "react"
import { useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { ShieldCheckIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { z } from "zod"

import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { GuardHealthStrip } from "@/components/shared/guard-health-strip"
import { InlineError } from "@/components/shared/inline-error"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { applyServerError } from "@/lib/form-errors"
import { formatDateTime } from "@/lib/format"
import { useGuardModel, useSetGuardModel } from "../hooks"
import type { OpsGuardModel } from "../types"

/** guard-service seçimi en geç bu kadar saniyede okur (`ops_api/api/guard.py`, KS). */
const APPLY_SECONDS = 30

/** `""` = Kapalı. */
const schema = z.object({ model: z.string() })
type Values = z.infer<typeof schema>

export function GuardModelCard() {
  const { t } = useTranslation()
  const q = useGuardModel()
  return (
    <section aria-labelledby="guard-model" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-wrap items-start gap-3">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <ShieldCheckIcon aria-hidden className="size-4" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id="guard-model" className="text-base font-semibold">
            {t("Koruma modeli")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t("Platform geneli; bütün kurumların anlamsal denetimi bu modelle yapılır.")}
          </p>
        </div>
        {q.data && <HealthBadge data={q.data} />}
      </div>
      {q.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : q.isError ? (
        <ErrorState error={q.error} onRetry={() => void q.refetch()} />
      ) : (
        <GuardModelForm key={q.data.model ?? ""} data={q.data} />
      )}
    </section>
  )
}

function HealthBadge({ data }: { data: OpsGuardModel }) {
  const { t } = useTranslation()
  if (!data.model) return <StatusBadge tone="neutral">{t("Kapalı")}</StatusBadge>
  const healthy = data.health.reachable && data.health.judge_healthy
  return <StatusBadge tone={healthy ? "success" : "danger"}>{healthy ? t("Sağlıklı") : t("Sağlıksız")}</StatusBadge>
}

function GuardModelForm({ data }: { data: OpsGuardModel }) {
  const { t } = useTranslation()
  const save = useSetGuardModel()
  const form = useForm<Values>({
    resolver: useMemo(() => zodResolver(schema), []),
    defaultValues: { model: data.model ?? "" },
  })
  const { errors, isDirty } = form.formState
  const last = data.changes.at(0)
  const onSubmit = form.handleSubmit((v) =>
    save.mutate(v.model || null, {
      onSuccess: (r) =>
        toast.success(
          r.model
            ? t("Koruma modeli: {{name}}. {{seconds}} sn içinde geçerli.", {
                name: r.name ?? r.model,
                seconds: APPLY_SECONDS,
              })
            : t("Koruma modeli kapatıldı.")
        ),
      onError: (error) => applyServerError(form, error, { guard_model_not_available: "model" }, ["model"]),
    })
  )
  return (
    <form onSubmit={(e) => void onSubmit(e)} noValidate className="flex flex-col gap-4">
      <GuardHealthStrip
        reachable={data.health.reachable}
        judgeHealthy={data.health.judge_healthy}
        judgeSelected={data.model !== null}
        errorAt={data.health.judge_error_at}
      />
      <FormField
        id="guard-model-select"
        label={t("Model")}
        error={errors.model?.message}
        help={t(
          "Liste kayıtlı ve açık sohbet modellerinden gelir. Değişiklik {{seconds}} sn içinde bütün kurumlarda geçerli olur.",
          { seconds: APPLY_SECONDS }
        )}
      >
        {(aria) => (
          <NativeSelect id="guard-model-select" {...aria} className="sm:max-w-md" {...form.register("model")}>
            {data.choices.map((c) => (
              <NativeSelectOption key={c.key} value={c.key}>
                {c.name}
              </NativeSelectOption>
            ))}
            <NativeSelectOption value="">{t("Kapalı — yalnızca kural katmanı")}</NativeSelectOption>
          </NativeSelect>
        )}
      </FormField>
      <InlineError>{errors.root?.message}</InlineError>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs text-muted-foreground">
          {last
            ? t("Son değişiklik: {{date}} · {{by}}", { date: formatDateTime(last.changed_at), by: last.changed_by })
            : t("Henüz değiştirilmedi.")}
        </p>
        <Button type="submit" disabled={!isDirty || save.isPending}>
          {save.isPending ? t("Kaydediliyor…") : t("Kaydet")}
        </Button>
      </div>
    </form>
  )
}
