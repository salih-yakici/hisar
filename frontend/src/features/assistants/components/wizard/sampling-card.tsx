/** Davranış › Gelişmiş (MAY): seçili modelin örnekleme parametreleri; alanlar, aralık ve öneri modelin şemasından. */
import { useEffect, useRef, useState } from "react"
import { useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { FormField } from "@/components/shared/form-field"
import { InlineError } from "@/components/shared/inline-error"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { formatDecimal } from "@/lib/format"
import { useAvailableModelsQuery } from "@/lib/models/hooks"
import {
  SAMPLING,
  cleanSampling,
  filledSampling,
  samplingForModel,
  samplingParamsFor,
  type SamplingParam,
} from "@/lib/models/sampling"
import { optionalNumber } from "@/features/assistants/wizard-values"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"

export function SamplingCard({ form }: { form: Form }) {
  const { t } = useTranslation()
  const models = useAvailableModelsQuery()
  const model = useWatch({ control: form.control, name: "model" })
  const values = useWatch({ control: form.control, name: "sampling" })
  const params = samplingParamsFor(models.data, model)
  // Sayaç yalnızca modele gidecek değerleri sayar (aralık dışı yazılan sayılmaz); liste yokken dolu değerler
  const set = Object.keys(params ? cleanSampling(values, params) : filledSampling(values)).length
  // Değer girilmişse açık gelir; sonra kullanıcının açıp kapatması korunur (alan boşalınca kapanmaz)
  const [open, setOpen] = useState(set > 0)

  // Model değişince yeni modelde olmayan ya da aralık dışı kalan değer düşer (kayıtta arka uç 422 vermesin)
  const previous = useRef(model)
  useEffect(() => {
    if (previous.current === model || params === null) return
    previous.current = model
    form.setValue("sampling", samplingForModel(form.getValues("sampling"), params), { shouldDirty: true })
  }, [form, model, params])

  return (
    <details className="rounded-lg border" open={open} onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary className="cursor-pointer px-4 py-3 text-sm font-medium select-none">
        {t("Gelişmiş")}
        <span className="ml-2 font-normal text-muted-foreground">
          {set > 0 ? t("· {{count}} ayar değiştirildi", { count: set }) : t("· modelin önerisiyle")}
        </span>
      </summary>
      <div className="flex flex-col gap-4 px-4 pt-1 pb-4">
        <p className="text-sm text-muted-foreground">
          {t(
            "Boş bırakılan alan modele gönderilmez; model kendi önerisiyle çalışır. Model değişince alanlar da değişir."
          )}
        </p>
        {models.isPending ? (
          <LoadingSkeleton rows={2} />
        ) : params === null ? (
          <div className="flex flex-wrap items-center gap-3">
            <InlineError error={models.error} />
            <Button type="button" variant="outline" size="sm" onClick={() => void models.refetch()}>
              {t("Tekrar dene")}
            </Button>
          </div>
        ) : params.length === 0 ? (
          <p className="text-sm">{t("Bu model için ayarlanabilir parametre yok.")}</p>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            {params.map((p) => (
              <SamplingInput key={p.name} form={form} param={p} />
            ))}
          </div>
        )}
      </div>
    </details>
  )
}

function SamplingInput({ form, param: p }: { form: Form; param: SamplingParam }) {
  const { t } = useTranslation()
  const name = `sampling.${p.name}` as const
  const value = useWatch({ control: form.control, name })
  const id = `wz-sampling-${p.name}`
  const range = t("Aralık {{min}}–{{max}}.", { min: formatDecimal(p.low), max: formatDecimal(p.high) })
  return (
    <FormField
      id={id}
      label={t("{{label}} ({{name}})", { label: t(SAMPLING[p.name].label), name: p.name })}
      error={form.formState.errors.sampling?.[p.name]?.message}
      help={`${t(SAMPLING[p.name].help)} ${range}`}
    >
      {(aria) => (
        <div className="flex items-center gap-2">
          <Input
            id={id}
            type="number"
            inputMode={p.integer ? "numeric" : "decimal"}
            min={p.low}
            max={p.high}
            step={p.step ?? (p.integer ? 1 : "any")}
            placeholder={t("Önerilen: {{value}}", { value: formatDecimal(p.default) })}
            className="w-40 tabular-nums"
            {...aria}
            {...form.register(name, { setValueAs: optionalNumber })}
          />
          {typeof value === "number" && (
            <Button
              type="button"
              variant="link"
              size="sm"
              // Dokunma hedefi mobilde ≥ 44 px; düğme kaybolunca odak boşalan girdiye döner
              className="h-auto min-h-11 px-0 sm:min-h-6"
              onClick={() => {
                form.setValue(name, null, { shouldDirty: true, shouldValidate: true })
                form.setFocus(name)
              }}
            >
              {t("Önerilene dön")}
            </Button>
          )}
        </div>
      )}
    </FormField>
  )
}
