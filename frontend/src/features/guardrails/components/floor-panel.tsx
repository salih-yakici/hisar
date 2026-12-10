/** Koruma › Taban: her profilde ve her kipte uygulanan kurallar; profil düzenleyen gevşetemez. Yalnızca
 * `platform.guardrails.floor` (kurum sahibi) değiştirir, diğerleri salt okur. Kurum anahtarı ("Korumayı tamamen
 * kapat", KYR) da burada ve aynı izinle; tabanda Yönlendir yok (`RulesEditor` `isFloor`). */
import { useMemo } from "react"
import { Controller, useForm } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { InlineError } from "@/components/shared/inline-error"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { UnsavedGuard } from "@/components/shared/unsaved-guard"
import { Button } from "@/components/ui/button"
import { applyServerError } from "@/lib/form-errors"
import { formatDateTime } from "@/lib/format"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import { useGuardFloor, useGuardStatus, useSaveFloor } from "../hooks/use-guard"
import { floorSchemaFor, type FloorValues } from "../schemas"
import type { GuardFloor, GuardStatus } from "../types"
import { ProtectionSwitch } from "./protection-switch"
import { RulesEditor } from "./rules-editor/rules-editor"

export function FloorPanel({ canEdit }: { canEdit: boolean }) {
  const floor = useGuardFloor()
  const status = useGuardStatus()
  const failed = floor.isError ? floor : status.isError ? status : null
  if (failed) return <ErrorState error={failed.error} onRetry={() => void failed.refetch()} />
  if (!floor.data || !status.data) return <LoadingSkeleton rows={5} />
  return (
    <div className="flex min-w-0 flex-col gap-6">
      {canEdit && <ProtectionSwitch off={status.data.protection_off ?? false} />}
      <FloorForm key={floor.data.updated_at ?? "ilk"} floor={floor.data} status={status.data} canEdit={canEdit} />
    </div>
  )
}

function FloorForm({ floor, status, canEdit }: { floor: GuardFloor; status: GuardStatus; canEdit: boolean }) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const resolver = useMemo(() => zodResolver(floorSchemaFor(limits)), [limits])
  const form = useForm<FloorValues>({ resolver, defaultValues: { rules: floor.rules } })
  const save = useSaveFloor()
  const { errors, isDirty } = form.formState
  const onSubmit = form.handleSubmit((v) =>
    save.mutate(v.rules, {
      onSuccess: () => toast.success(t("Taban kaydedildi; her profilde uygulanır.")),
      onError: (error) => applyServerError(form, error, { guard_topic_limit_reached: "rules.topics" }, ["rules"]),
    })
  )
  return (
    <form onSubmit={(e) => void onSubmit(e)} noValidate className="flex min-w-0 flex-col gap-6">
      <UnsavedGuard dirty={isDirty && !save.isPending} />
      <div className="flex flex-col gap-1">
        <p className="max-w-prose text-sm">
          {t("Tabandaki kurallar her profilde ve her kipte uygulanır; profil düzenleyen gevşetemez.")}
        </p>
        <p className="text-xs text-muted-foreground">
          {canEdit
            ? t("Tabanı yalnızca kurum sahibi değiştirir.")
            : t("Tabanı kurum sahibi değiştirir; burada salt okunur.")}
          {floor.updated_at && ` ${t("Son değişiklik: {{date}}", { date: formatDateTime(floor.updated_at) })}`}
        </p>
      </div>
      <fieldset disabled={!canEdit} className="min-w-0">
        <legend className="sr-only">{t("Taban kuralları")}</legend>
        <Controller
          control={form.control}
          name="rules"
          render={({ field }) => (
            <RulesEditor
              value={field.value}
              onChange={field.onChange}
              status={status}
              canManage={canEdit}
              isFloor
              errors={{ custom: errors.rules?.custom?.message, topics: errors.rules?.topics?.message }}
            />
          )}
        />
      </fieldset>
      {canEdit && (
        <div
          role="region"
          aria-label={t("Kaydet")}
          className="sticky bottom-4 z-10 flex flex-wrap items-center gap-3 rounded-xl border bg-card/95 p-4 shadow-lg backdrop-blur-md"
        >
          <div className="min-w-0 flex-1" aria-live="polite">
            <InlineError>{errors.root?.message}</InlineError>
            {!errors.root && (
              <p className="text-sm text-muted-foreground">
                {isDirty ? t("Kaydedilmemiş değişiklik var.") : t("Değişiklik yok.")}
              </p>
            )}
          </div>
          <Button type="button" variant="ghost" disabled={!isDirty || save.isPending} onClick={() => form.reset()}>
            {t("Vazgeç")}
          </Button>
          <Button type="submit" disabled={!isDirty || save.isPending}>
            {save.isPending ? t("Kaydediliyor…") : t("Tabanı kaydet")}
          </Button>
        </div>
      )}
    </form>
  )
}
