/** API'de yazma (ADR-046): onaylı yazma açıkken, uygulamanın API'den çağırdığı asistan için ayrı karar. */
import { Controller, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { InlineError } from "@/components/shared/inline-error"
import { StatusBadge } from "@/components/shared/status-badge"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"

/** `writeTools`: yazma izni açık sistemlerin yazan araçları. Otomatik listede olup artık açık olmayan ad (uç yeni ad aldı
 * ya da kapandı) işaretli kalır: sunucu onunla kaydı reddeder, kaldırmak kullanıcının kararıdır. */
export function ApiWritePicker({ form, writeTools }: { form: Form; writeTools: string[] }) {
  const { t } = useTranslation()
  const mode = useWatch({ control: form.control, name: "api_write" })
  const options = [
    { value: "off" as const, label: t("Kapalı"), help: t("API'den çağrıldığında yazma araçları verilmez.") },
    {
      value: "approve" as const,
      label: t("Onaylı"),
      help: t("Çalıştırma durur, uygulaman işlemi onaylar ya da reddeder (requires_action)."),
    },
    {
      value: "auto" as const,
      label: t("Listede otomatik"),
      help: t("Seçtiğin araçlar onaysız çalışır; diğerleri onay ister. Her işlem denetim kaydına yazılır."),
    },
  ]
  return (
    <fieldset className="mt-3 flex flex-col gap-2 rounded-lg border p-3">
      <legend className="px-1 text-sm font-medium">{t("API'de yazma")}</legend>
      <Controller
        control={form.control}
        name="api_write"
        render={({ field }) => (
          <div className="grid gap-2 sm:grid-cols-3" role="radiogroup" aria-label={t("API'de yazma")}>
            {options.map((o) => (
              <label
                key={o.value}
                className={cn(
                  "flex cursor-pointer flex-col gap-0.5 rounded-md border p-2 text-sm has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-ring/50",
                  field.value === o.value ? "border-primary/50 bg-primary/5" : "hover:border-border-strong"
                )}
              >
                <span className="flex items-center gap-2 font-medium">
                  <input
                    type="radio"
                    name="api_write"
                    className="accent-[var(--primary)]"
                    checked={field.value === o.value}
                    onChange={() => field.onChange(o.value)}
                  />
                  {o.label}
                </span>
                <span className="text-xs text-muted-foreground">{o.help}</span>
              </label>
            ))}
          </div>
        )}
      />
      {mode === "auto" && (
        <Controller
          control={form.control}
          name="api_auto_tools"
          render={({ field }) => (
            <div className="flex flex-col gap-1.5">
              <span className="text-label text-warning">
                {t(
                  "Otomatik araçlar insan onayı olmadan dış sistemde değişiklik yapar; yalnızca düşük riskli olanları seç."
                )}
              </span>
              <div className="flex flex-wrap gap-3">
                {[...writeTools, ...field.value.filter((x) => !writeTools.includes(x))].map((tool) => (
                  <label key={tool} className="flex items-center gap-2 font-mono text-label">
                    <input
                      type="checkbox"
                      className="accent-[var(--primary)]"
                      checked={field.value.includes(tool)}
                      onChange={(e) =>
                        field.onChange(
                          e.target.checked ? [...field.value, tool] : field.value.filter((x) => x !== tool)
                        )
                      }
                    />
                    {tool}{" "}
                    {!writeTools.includes(tool) && <StatusBadge tone="warning">{t("Artık açık değil")}</StatusBadge>}
                  </label>
                ))}
              </div>
              {form.formState.errors.api_auto_tools?.message && (
                <InlineError data-invalid tabIndex={-1} className="text-xs">
                  {t(form.formState.errors.api_auto_tools.message)}
                </InlineError>
              )}
            </div>
          )}
        />
      )}
    </fieldset>
  )
}
