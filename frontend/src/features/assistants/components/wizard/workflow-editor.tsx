/** İş akışı düzenleyicisi (PY K2): planın içermesi gereken satırlar, sırasıyla, "zorunlu" işaretiyle. Satır sayısı
 * kurumun `plan_steps_per_run` kısıtı; sıra yukarı / aşağı düğmeleriyle (sürükle-bırak yok, ADR-006). */
import { useFieldArray } from "react-hook-form"
import { ArrowDownIcon, ArrowUpIcon, PlusIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { WORKFLOW_TEXT_MAX } from "@/features/assistants/plan-mode"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"

const NEW_ROW = { text: "", required: false }

export function WorkflowEditor({ form }: { form: Form }) {
  const { t } = useTranslation()
  const max = useTenantLimits().plan_steps_per_run
  const rows = useFieldArray({ control: form.control, name: "workflow" })
  const errors = form.formState.errors.workflow
  const rootError = errors?.root?.message ?? errors?.message
  const count = rows.fields.length
  return (
    <div role="group" aria-labelledby="wz-workflow-title" className="flex flex-col gap-3 rounded-lg border p-4">
      <div className="flex flex-col gap-1">
        <span id="wz-workflow-title" className="text-sm font-medium">
          {t("İş akışı")}
        </span>
        <p id="wz-workflow-help" className="text-label text-muted-foreground">
          {t(
            "Planın içermesi gereken adımlar, sırasıyla. Zorunlu adım atlanamaz: zorunlu satır varken asistan her işte önce plan yapar, adım yapılamazsa cevapta söyler."
          )}
        </p>
      </div>
      {count === 0 ? (
        <p className="text-label text-muted-foreground">
          {t("Satır yok: asistan planı kendisi kurar. Her işte izlenecek adımlar varsa sırayla ekle.")}
        </p>
      ) : (
        <ol className="flex flex-col gap-2">
          {rows.fields.map((row, i) => {
            const id = `wz-workflow-${i}`
            const error = errors?.[i]?.text?.message
            const n = i + 1
            return (
              <li key={row.id} className="flex flex-col gap-1.5 sm:flex-row sm:items-start sm:gap-2">
                <div className="flex min-w-0 flex-1 items-start gap-2">
                  <span
                    aria-hidden
                    className="w-5 shrink-0 pt-2 text-right text-label text-muted-foreground tabular-nums"
                  >
                    {n}.
                  </span>
                  <div className="flex min-w-0 flex-1 flex-col gap-1">
                    <Input
                      id={id}
                      autoComplete="off"
                      maxLength={WORKFLOW_TEXT_MAX}
                      aria-label={t("İş akışı satırı {{n}}", { n })}
                      aria-invalid={!!error}
                      aria-describedby={error ? `${id}-error` : undefined}
                      {...form.register(`workflow.${i}.text`)}
                    />
                    {error && (
                      <p id={`${id}-error`} className="text-xs text-destructive">
                        {t(error)}
                      </p>
                    )}
                  </div>
                </div>
                <div className="flex items-center gap-1 pl-7 sm:pl-0">
                  <label className="flex h-9 cursor-pointer items-center gap-1.5 px-1 text-label max-md:h-11">
                    <input
                      type="checkbox"
                      className="size-4 accent-[var(--primary)]"
                      aria-label={t("Satır {{n}}: zorunlu", { n })}
                      {...form.register(`workflow.${i}.required`)}
                    />
                    {t("Zorunlu")}
                  </label>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="max-md:size-11"
                    aria-label={t("Satır {{n}}: yukarı taşı", { n })}
                    disabled={i === 0}
                    onClick={() => rows.move(i, i - 1)}
                  >
                    <ArrowUpIcon aria-hidden />
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="max-md:size-11"
                    aria-label={t("Satır {{n}}: aşağı taşı", { n })}
                    disabled={i === count - 1}
                    onClick={() => rows.move(i, i + 1)}
                  >
                    <ArrowDownIcon aria-hidden />
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    className="max-md:size-11"
                    aria-label={t("Satır {{n}}: sil", { n })}
                    onClick={() => rows.remove(i)}
                  >
                    <Trash2Icon aria-hidden />
                  </Button>
                </div>
              </li>
            )
          })}
        </ol>
      )}
      {rootError && <p className="text-label text-destructive">{t(rootError)}</p>}
      <div className="flex flex-wrap items-center gap-3">
        <Button type="button" variant="outline" disabled={count >= max} onClick={() => rows.append({ ...NEW_ROW })}>
          <PlusIcon aria-hidden />
          {t("Satır ekle")}
        </Button>
        <span className="text-xs text-muted-foreground tabular-nums">
          {t("{{count}} / {{max}} satır (kurumun plan adımı sınırı)", { count, max })}
        </span>
      </div>
    </div>
  )
}
