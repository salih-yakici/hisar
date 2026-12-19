/** Davranış › Plan (PY, docs/07 › Planla-yürüt): plan modu (Kapalı / Gerektiğinde / Her zaman), "Planı önce bana sor"
 * (Kapalı modda pasif, K1) ve iş akışı (K2). Kapalı modda iş akışı ve plan onayı tanıma gitmez (`definitionOf`);
 * satırlar formda kalır, mod yeniden açılınca geri gelir. */
import { Controller, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { WorkflowEditor } from "@/features/assistants/components/wizard/workflow-editor"
import { ToggleCard } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { PLAN_MODES, planModeLabel } from "@/features/assistants/plan-mode"
import type { PlanMode } from "@/features/assistants/types"

/** Plan bölümündeki alanlar: hata eşlemesi (bölüm açılır). */
export const PLAN_FIELDS = ["plan_mode", "plan_approval", "workflow"] as const

const isMode = (v: string): v is PlanMode => PLAN_MODES.some((m) => m.value === v)

/** Bölüm başlığının özeti: mod, açıksa plan onayı ve iş akışı satır sayısı. */
export function usePlanSummary(form: Form): string {
  const { t } = useTranslation()
  const [mode, approval, workflow] = useWatch({ control: form.control, name: PLAN_FIELDS })
  const parts = [t(planModeLabel(mode))]
  if (mode !== "off" && approval) parts.push(t("plan onayı"))
  if (mode !== "off" && workflow.length > 0) {
    const required = workflow.filter((w) => w.required).length
    parts.push(
      required > 0
        ? t("{{count}} satırlık iş akışı ({{required}} zorunlu)", { count: workflow.length, required })
        : t("{{count}} satırlık iş akışı", { count: workflow.length })
    )
  }
  return parts.join(" · ")
}

export function PlanSettings({ form }: { form: Form }) {
  const { t } = useTranslation()
  const mode = useWatch({ control: form.control, name: "plan_mode" })
  const kept = useWatch({ control: form.control, name: "workflow" }).length
  const off = mode === "off"
  return (
    <div className="flex flex-col gap-3">
      <Controller
        control={form.control}
        name="plan_mode"
        render={({ field }) => (
          <div className="flex flex-col gap-2">
            <div className="flex flex-col gap-1">
              <span id="wz-plan-mode-title" className="text-sm font-medium">
                {t("Plan modu")}
              </span>
              <p id="wz-plan-mode-description" className="text-label text-muted-foreground">
                {t(
                  "Çok adımlı işte asistan önce planı çıkarır, adımları sırayla yürütür ve plan kartını sohbette günceller; kullanıcı istediğinde durdurur. Sesli görüşmede plan yapılmaz."
                )}
              </p>
            </div>
            <RadioGroup
              aria-labelledby="wz-plan-mode-title"
              aria-describedby="wz-plan-mode-description"
              value={field.value}
              onValueChange={(v) => isMode(v) && field.onChange(v)}
            >
              {PLAN_MODES.map((m) => {
                const id = `wz-plan-${m.value}`
                const checked = field.value === m.value
                return (
                  <label
                    key={m.value}
                    htmlFor={id}
                    className={cn(
                      "flex cursor-pointer items-start gap-3 rounded-lg border p-3 transition-[border-color,background-color] duration-150",
                      checked ? "border-primary/50 bg-primary/5" : "hover:border-border-strong"
                    )}
                  >
                    <RadioGroupItem id={id} value={m.value} aria-describedby={`${id}-help`} className="mt-0.5" />
                    <span className="flex min-w-0 flex-col gap-0.5">
                      <span className="text-sm font-medium">{t(m.label)}</span>
                      <span id={`${id}-help`} className="text-xs break-words text-muted-foreground">
                        {t(m.help)}
                      </span>
                    </span>
                  </label>
                )
              })}
            </RadioGroup>
          </div>
        )}
      />
      <Controller
        control={form.control}
        name="plan_approval"
        render={({ field }) => (
          <ToggleCard
            checked={!off && field.value}
            onChange={field.onChange}
            disabled={off}
            title={t("Planı önce bana sor")}
            body={
              off
                ? t("Plan modu kapalıyken kullanılmaz.")
                : t(
                    "Plan çıkınca ilk adımdan önce onayına sunulur; onaylamadan işe başlanmaz. Yazma işlemleri yine ayrıca sorulur. Otonom görevlerde ve kullanıcısız API'de sorulmaz."
                  )
            }
          />
        )}
      />
      {off ? (
        <p className="text-label text-muted-foreground">
          {kept > 0
            ? t("Plan modu kapalı: iş akışındaki {{count}} satır kaydedilmez.", { count: kept })
            : t("İş akışı, plan modu açıkken tanımlanır.")}
        </p>
      ) : (
        <WorkflowEditor form={form} />
      )}
    </div>
  )
}
