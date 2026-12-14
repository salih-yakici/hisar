/** Davranış › Gelişmiş (SAS): yaratıcılık, araç turu sınırı, özet payı ve modelin örnekleme ayarları; katlı bölümün
 * başlık özeti `useAdvancedStatus`. */
import { useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { FormField } from "@/components/shared/form-field"
import { Input } from "@/components/ui/input"
import { formatDecimal } from "@/lib/format"
import { KEEP_PCT } from "@/features/assistants/schemas"
import { optionalNumber } from "@/features/assistants/wizard-values"
import { SamplingCard, useSamplingCount } from "@/features/assistants/components/wizard/sampling-card"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"

/** Kod çalıştıran asistan için önerilen en az araç turu. */
export const CODE_EXEC_TURNS = 16

/** Gelişmiş başlığının özeti: yaratıcılık, araç turu, örnekleme; kod çalıştıran asistanda tur azsa öneri. */
export function useAdvancedStatus(form: Form): string {
  const { t } = useTranslation()
  const temperature = useWatch({ control: form.control, name: "temperature" })
  const turns = useWatch({ control: form.control, name: "max_tool_calls" })
  const codeExec = useWatch({ control: form.control, name: "code_exec" })
  const sampling = useSamplingCount(form)
  const parts = [
    t("Yaratıcılık {{value}} · {{turns}} araç turu", {
      value: formatDecimal(temperature),
      turns: Number.isFinite(turns) ? turns : "—",
    }),
    sampling > 0 ? t("{{count}} örnekleme ayarı", { count: sampling }) : t("model önerisiyle"),
  ]
  if (codeExec && turns < CODE_EXEC_TURNS)
    parts.push(t("kod için en az {{min}} tur önerilir", { min: CODE_EXEC_TURNS }))
  return parts.join(" · ")
}

export function BehaviorAdvanced({ form }: { form: Form }) {
  const { errors } = form.formState
  const temperature = useWatch({ control: form.control, name: "temperature" })
  const turns = useWatch({ control: form.control, name: "max_tool_calls" })
  const codeExec = useWatch({ control: form.control, name: "code_exec" })
  const { t } = useTranslation()
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-col gap-2">
        <label htmlFor="wz-temp" className="flex items-center justify-between text-sm font-medium">
          {t("Yaratıcılık (temperature)")}
          <span className="font-mono text-xs text-muted-foreground tabular-nums">{temperature.toFixed(1)}</span>
        </label>
        <input
          id="wz-temp"
          type="range"
          min={0}
          max={1}
          step={0.1}
          className="w-full accent-[var(--primary)]"
          {...form.register("temperature", { valueAsNumber: true })}
        />
        <div className="flex justify-between text-xs text-muted-foreground">
          <span>{t("Tutarlı — doküman sorularında önerilen")}</span>
          <span>{t("Yaratıcı")}</span>
        </div>
      </div>
      <FormField
        id="wz-turns"
        label={t("Araç turu sınırı")}
        error={errors.max_tool_calls?.message}
        help={
          codeExec && turns < CODE_EXEC_TURNS
            ? t("Kod çalıştıran asistanda en az {{min}} önerilir (dosya okuma, hesap, grafik, rapor ayrı turlar).", {
                min: CODE_EXEC_TURNS,
              })
            : t("Bir cevapta en çok kaç araç adımı (arama, kod, bağlı sistem). Kurumun sınırını aşamaz.")
        }
      >
        {(aria) => (
          <Input
            id="wz-turns"
            type="number"
            inputMode="numeric"
            min={1}
            max={64}
            className="w-28 tabular-nums"
            {...aria}
            {...form.register("max_tool_calls", { valueAsNumber: true })}
          />
        )}
      </FormField>
      <FormField
        id="wz-keep"
        label={t("Özetten sonra aynen kalan kısım (%)")}
        error={errors.context_keep_pct?.message}
        help={t(
          "Uzun konuşmada eski kısım özetlenir; özet eşiğinin bu yüzdesi kadar son kısım aynen kalır. Boşsa kurumun ayarı."
        )}
      >
        {(aria) => (
          <Input
            id="wz-keep"
            type="number"
            inputMode="numeric"
            min={KEEP_PCT.min}
            max={KEEP_PCT.max}
            placeholder={t("Kurum ayarı")}
            className="w-28 tabular-nums"
            {...aria}
            {...form.register("context_keep_pct", { setValueAs: optionalNumber })}
          />
        )}
      </FormField>
      <SamplingCard form={form} />
    </div>
  )
}
