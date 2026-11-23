/** Alt asistanlar (ADR-047): seçim kartı ve bilgi. */
import { Controller, useWatch } from "react-hook-form"
import { UsersIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Input } from "@/components/ui/input"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { type Definition, hasDefinition } from "@/features/assistants/types"
import { CapabilitySection } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"

/**
 * Diğer asistanlar (ADR-047, ADR-054): kurumun yayınlanmış başka asistanlarına soru sorar ya da iş verir (asistan
 * araç olarak). Alt asistanın yazma işlemi bu sohbette onaya gelir; alt asistanın da alt asistanı olabilir (en çok
 * iki seviye); aynı turda birden çok asistana sorulabilir. Harcama aynı anahtara.
 */
export function DelegatesCard({ form, self }: { form: Form; self?: string }) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const assistants = useAssistants()
  const chosen = useWatch({ control: form.control, name: "delegates" })
  const options = (assistants.data ?? []).filter((a) => a.slug !== self && a.published_version != null)
  const error = form.formState.errors.delegates
  const message = error?.message ?? (Array.isArray(error) ? error.find(Boolean)?.when?.message : undefined)
  return (
    <CapabilitySection
      id="wz-sub-assistant"
      icon={UsersIcon}
      title={t("Diğer asistanlar")}
      selected={chosen.length}
      total={options.length}
      error={message ? t(message) : undefined}
    >
      <Controller
        control={form.control}
        name="delegates"
        render={({ field }) => (
          <div className="flex flex-col gap-3">
            <p className="text-label text-muted-foreground">
              {t(
                "Asistan, gerektiğinde kurumunun başka bir asistanına soru sorar ya da iş verir ve cevabını kullanır (ör. İK asistanı politika sorularını Politika asistanına sorar). Birden çok asistana aynı anda sorabilir. Alt asistanın yazma işlemleri bu sohbette senin onayına gelir; alt asistan da kendi alt asistanlarına sorabilir (en çok iki seviye). En fazla {{max}}.",
                { max: limits.delegates_per_assistant }
              )}
            </p>
            {options.length === 0 ? (
              <p className="text-label text-muted-foreground">{t("Seçilebilecek yayınlanmış başka asistan yok.")}</p>
            ) : (
              <ul className="flex flex-col gap-2">
                {options.map((a) => {
                  const index = field.value.findIndex((d) => d.assistant === a.slug)
                  const on = index >= 0
                  return (
                    <li key={a.slug} className="flex flex-col gap-2 rounded-lg border p-3">
                      <label className="flex items-center gap-2 text-sm font-medium">
                        <input
                          type="checkbox"
                          className="size-4 shrink-0 accent-[var(--primary)]"
                          checked={on}
                          disabled={!on && field.value.length >= 3}
                          onChange={(e) =>
                            field.onChange(
                              e.target.checked
                                ? [...field.value, { assistant: a.slug, when: a.description ?? "" }]
                                : field.value.filter((d) => d.assistant !== a.slug)
                            )
                          }
                        />
                        {a.name}
                      </label>
                      {hasDefinition(a) && <DelegateFacts assistant={a} self={self} />}
                      {on && (
                        <div className="flex flex-col gap-1 pl-6">
                          <label htmlFor={`wz-alt-${a.slug}`} className="text-xs text-muted-foreground">
                            {t("Ne zaman sorulsun?")}
                          </label>
                          <Input
                            id={`wz-alt-${a.slug}`}
                            value={field.value[index].when}
                            maxLength={300}
                            placeholder={t("ör. İzin, yan haklar ve çalışma saatleri politikası soruları")}
                            onChange={(e) =>
                              field.onChange(
                                field.value.map((d, j) => (j === index ? { ...d, when: e.target.value } : d))
                              )
                            }
                          />
                        </div>
                      )}
                    </li>
                  )
                })}
              </ul>
            )}
          </div>
        )}
      />
    </CapabilitySection>
  )
}
/** Alt asistanın kendi yetenekleri (bilgi): onaylı yazma ve onun alt asistanları (ikinci seviye). */
function DelegateFacts({ assistant: a, self }: { assistant: { definition: Definition; name: string }; self?: string }) {
  const { t } = useTranslation()
  const own = (a.definition.delegates ?? []).map((d) => d.assistant).filter((s) => s !== self)
  const writes = !!a.definition.mcp_write && (a.definition.mcp ?? []).length > 0
  if (!own.length && !writes) return null
  return (
    <p className="pl-6 text-xs break-words text-muted-foreground">
      {[
        writes ? t("Onaylı yazma açık: yazma işlemleri onayına gelir") : null,
        own.length ? t("Kendi alt asistanları: {{names}}", { names: own.join(", ") }) : null,
      ]
        .filter(Boolean)
        .join(" · ")}
    </p>
  )
}
