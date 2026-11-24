/** Arama kipi kartı (RM): Doküman araması seçiliyken asistanın aramaya nasıl karar vereceği. */
import { Controller } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { StatusBadge } from "@/components/shared/status-badge"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { RECOMMENDED_RETRIEVAL_MODE, RETRIEVAL_MODES } from "@/features/assistants/retrieval"
import type { RetrievalMode } from "@/features/assistants/types"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"

const isMode = (v: string): v is RetrievalMode => RETRIEVAL_MODES.some((m) => m.value === v)

export function RetrievalCard({ form }: { form: Form }) {
  const { t } = useTranslation()
  return (
    <Controller
      control={form.control}
      name="retrieval_mode"
      render={({ field }) => (
        <div className="flex flex-col gap-3 rounded-lg border p-4">
          <div className="flex flex-col gap-1">
            <span id="wz-retrieval-title" className="text-sm font-medium">
              {t("Arama kipi")}
            </span>
            <p id="wz-retrieval-description" className="text-label text-muted-foreground">
              {t("Asistanın dokümanlarda ne zaman arayacağı.")}{" "}
              {t(
                "“Gerektiğinde ara” önerilen kiptir ama ölçümle doğrulanana kadar varsayılan değildir; yeni asistan “Her soruda ara” ile başlar."
              )}
            </p>
          </div>
          <RadioGroup
            aria-labelledby="wz-retrieval-title"
            aria-describedby="wz-retrieval-description"
            value={field.value}
            onValueChange={(v) => isMode(v) && field.onChange(v)}
          >
            {RETRIEVAL_MODES.map((mode) => {
              const id = `wz-retrieval-${mode.value}`
              const checked = field.value === mode.value
              return (
                <label
                  key={mode.value}
                  htmlFor={id}
                  className={cn(
                    "flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-[border-color,background-color] duration-150",
                    checked ? "border-primary/50 bg-primary/5" : "hover:border-border-strong"
                  )}
                >
                  <RadioGroupItem id={id} value={mode.value} aria-describedby={`${id}-help`} className="mt-0.5" />
                  <span className="flex min-w-0 flex-col gap-0.5">
                    <span className="flex flex-wrap items-center gap-1.5 text-sm font-medium">
                      {t(mode.label)}
                      {mode.value === RECOMMENDED_RETRIEVAL_MODE && (
                        <StatusBadge tone="success">{t("Önerilen")}</StatusBadge>
                      )}
                    </span>
                    <span id={`${id}-help`} className="text-xs break-words text-muted-foreground">
                      {t(mode.help)}
                    </span>
                  </span>
                </label>
              )
            })}
          </RadioGroup>
        </div>
      )}
    />
  )
}
