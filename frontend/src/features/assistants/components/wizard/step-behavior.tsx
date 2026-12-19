/** Sihirbaz adımı: davranış (açıkta model, düşünme (RE), çıktı biçimi, talimat; katlı Çalışma biçimi ve Gelişmiş; sonda koruma
 * profili ve anlamsal denetim). */
import { useCallback, type ReactNode } from "react"
import { useWatch } from "react-hook-form"
import type { FieldErrors } from "react-hook-form"
import { ListChecksIcon, RouteIcon, SlidersHorizontalIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { distinctModels } from "@/lib/models/distinct"
import { useAvailableModels, useModelLabel } from "@/lib/models/hooks"
import { formatNumber } from "@/lib/format"
import type { Template } from "../../types"
import type { WizardValues } from "@/features/assistants/schemas"
import { BehaviorAdvanced, useAdvancedStatus } from "@/features/assistants/components/wizard/behavior-advanced"
import {
  BEHAVIOR_TOGGLES,
  BehaviorToggles,
  useToggleCount,
} from "@/features/assistants/components/wizard/behavior-toggles"
import { PLAN_FIELDS, PlanSettings, usePlanSummary } from "@/features/assistants/components/wizard/plan-settings"
import { useSamplingCount } from "@/features/assistants/components/wizard/sampling-card"
import { ReasoningField } from "@/features/assistants/components/wizard/reasoning-field"
import { CapabilitySection, StepHead } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"
import { k } from "@/lib/i18n"

/** Katın alanlarından ilk hata mesajı (iç içe alan, ör. örnekleme, ilk alt hatasıyla): varsa kat açılır. */
function firstError(errors: FieldErrors<WizardValues>, names: (keyof WizardValues)[]): string | undefined {
  for (const name of names) {
    const e = errors[name]
    if (!e) continue
    if (typeof e.message === "string" && e.message) return e.message
    const nested = Object.values(e).find(
      (x): x is { message: string } =>
        typeof x === "object" && x !== null && "message" in x && typeof x.message === "string"
    )
    if (nested) return nested.message
  }
  return undefined
}

/** Koruma yuvasına verilen denetimli değerler (KS): profil (`""` kurum varsayılanı), anlamsal denetim ve "Koruma
 * kapalı" (KYR; kapatınca profil boşalır). */
export interface GuardSlot {
  profile: string
  onProfile: (id: string) => void
  enabled: boolean
  onEnabled: (on: boolean) => void
  semantic: boolean
  onSemantic: (on: boolean) => void
  /** Değeri formu kirletmeden yazar (taban kilidi düzeltmesi) */
  onSemanticSync: (on: boolean) => void
  profileError?: string
  semanticError?: string
}

export function StepBehavior({
  form,
  templates,
  guard,
}: {
  form: Form
  templates: Template[]
  /** Koruma bölümünün içeriği (profil seçimi ve anlamsal anahtar); rota katmanı verir — özellikler birbirini import
   * etmez */
  guard?: (slot: GuardSlot) => ReactNode
}) {
  const { errors } = form.formState
  const model = useWatch({ control: form.control, name: "model" })
  const slug = useWatch({ control: form.control, name: "template_slug" })
  const template = templates.find((x) => x.slug === slug)
  const { t } = useTranslation()
  const availableModels = useAvailableModels()
  const modelLabel = useModelLabel()
  const toggles = useToggleCount(form)
  const plan = usePlanSummary(form)
  // İş akışı satırının hatası alan düzeyinde (`workflow.<i>.text`): bölüm açılsın, başlıkta genel ileti
  const planError =
    firstError(errors, [...PLAN_FIELDS]) ?? (errors.workflow ? k("İş akışında düzeltilecek satır var.") : undefined)
  const advanced = useAdvancedStatus(form)
  const sampling = useSamplingCount(form)
  const guardProfile = useWatch({ control: form.control, name: "guard_profile" })
  const semanticGuard = useWatch({ control: form.control, name: "semantic_guard" })
  const guardEnabled = useWatch({ control: form.control, name: "guard_enabled" })
  const onProfile = useCallback((id: string) => form.setValue("guard_profile", id, { shouldDirty: true }), [form])
  const onEnabled = useCallback(
    (on: boolean) => {
      form.setValue("guard_enabled", on, { shouldDirty: true })
      if (!on) form.setValue("guard_profile", "", { shouldDirty: true, shouldValidate: true })
    },
    [form]
  )
  const onSemantic = useCallback((on: boolean) => form.setValue("semantic_guard", on, { shouldDirty: true }), [form])
  const onSemanticSync = useCallback(
    (on: boolean) => form.setValue("semantic_guard", on, { shouldDirty: false }),
    [form]
  )
  return (
    <>
      <StepHead title={t("Davranış")} body={t("Model ve talimat; ayrıntılı ayarlar aşağıdaki bölümlerde.")} />
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField
          id="wz-model"
          label={t("Model")}
          error={errors.model?.message}
          help={(() => {
            const m = availableModels.find((x) => x.role === model)
            return m && t("Bağlam: {{value}} token", { value: formatNumber(m.context) })
          })()}
        >
          {(aria) => (
            <NativeSelect id="wz-model" {...aria} {...form.register("model")}>
              {(availableModels.length
                ? distinctModels(availableModels, model)
                : [{ role: model, name: modelLabel(model) }]
              ).map((m) => (
                <NativeSelectOption key={m.role} value={m.role}>
                  {m.name}
                </NativeSelectOption>
              ))}
            </NativeSelect>
          )}
        </FormField>
        <ReasoningField form={form} />
        <FormField
          id="wz-format"
          label={t("Çıktı biçimi")}
          error={errors.output_format?.message}
          help={t("Markdown: başlık, madde, tablo.")}
        >
          {(aria) => (
            <NativeSelect id="wz-format" {...aria} {...form.register("output_format")}>
              <NativeSelectOption value="markdown">{t("Biçimli (markdown)")}</NativeSelectOption>
              <NativeSelectOption value="text">{t("Düz metin")}</NativeSelectOption>
            </NativeSelect>
          )}
        </FormField>
      </div>
      <FormField
        id="wz-prompt"
        label={t("Talimat (sistem promptu)")}
        error={errors.system_prompt?.message}
        help={t("Kaynak gösterme ve uydurmama kurallarını silme; skill'ler bunun sonuna eklenir.")}
      >
        {(aria) => (
          <Textarea
            id="wz-prompt"
            rows={12}
            className="font-mono text-label"
            {...aria}
            {...form.register("system_prompt")}
          />
        )}
      </FormField>
      {template && (
        <Button
          type="button"
          variant="link"
          size="sm"
          className="h-auto w-fit px-0"
          onClick={() => form.setValue("system_prompt", template.definition.system_prompt, { shouldDirty: true })}
        >
          {t("Şablondaki talimata dön")}
        </Button>
      )}
      <CapabilitySection id="behavior-plan" icon={RouteIcon} title={t("Plan")} summary={plan} error={planError}>
        <PlanSettings form={form} />
      </CapabilitySection>
      <CapabilitySection
        id="behavior-work"
        icon={ListChecksIcon}
        title={t("Çalışma biçimi")}
        selected={toggles}
        total={BEHAVIOR_TOGGLES.length}
        error={firstError(errors, [...BEHAVIOR_TOGGLES, "task_memory"])}
      >
        <BehaviorToggles form={form} />
      </CapabilitySection>
      <CapabilitySection
        id="behavior-advanced"
        icon={SlidersHorizontalIcon}
        title={t("Gelişmiş")}
        summary={advanced}
        defaultOpen={sampling > 0}
        error={firstError(errors, ["temperature", "max_tool_calls", "context_keep_pct", "sampling"])}
      >
        <BehaviorAdvanced form={form} />
      </CapabilitySection>
      <section aria-labelledby="behavior-guard-title" className="flex flex-col gap-3 border-t pt-5">
        <div className="flex flex-col gap-1">
          <h3 id="behavior-guard-title" className="text-base font-semibold">
            {t("Koruma")}
          </h3>
          <p className="text-sm text-muted-foreground">
            {t("Kişisel veri maskeleme ve içerik denetimi; kurallar Koruma sayfasındaki profillerde.")}
          </p>
        </div>
        {guard ? (
          guard({
            profile: guardProfile,
            onProfile,
            enabled: guardEnabled,
            onEnabled,
            semantic: semanticGuard,
            onSemantic,
            onSemanticSync,
            profileError: errors.guard_profile?.message,
            semanticError: errors.semantic_guard?.message,
          })
        ) : (
          <p className="text-sm text-muted-foreground">
            {t("Koruma profilleri kurum genelinde, Koruma sayfasından yönetilir.")}
          </p>
        )}
      </section>
    </>
  )
}
