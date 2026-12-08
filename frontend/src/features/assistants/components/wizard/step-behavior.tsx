/** Sihirbaz adımları: davranış (model, talimat, biçim) ve koruma bilgisi. */
import type { ReactNode } from "react"
import { useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { distinctModels } from "@/lib/models/distinct"
import { useAvailableModels, useModelLabel } from "@/lib/models/hooks"
import { formatNumber } from "@/lib/format"
import type { Template } from "../../types"
import { BehaviorAdvanced } from "@/features/assistants/components/wizard/behavior-advanced"
import { BehaviorToggles } from "@/features/assistants/components/wizard/behavior-toggles"
import { StepHead } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"

export function StepBehavior({ form, templates }: { form: Form; templates: Template[] }) {
  const { errors } = form.formState
  const model = useWatch({ control: form.control, name: "model" })
  const slug = useWatch({ control: form.control, name: "template_slug" })
  const template = templates.find((x) => x.slug === slug)
  const { t } = useTranslation()
  const availableModels = useAvailableModels()
  const modelLabel = useModelLabel()
  return (
    <>
      <StepHead
        title={t("Davranış")}
        body={t("Model, yaratıcılık ve talimat. Talimat asistanın temel kurallarıdır.")}
      />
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
      <div className="flex flex-col gap-2">
        <BehaviorAdvanced form={form} />
        <BehaviorToggles form={form} />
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
    </>
  )
}
export function StepGuard({ guard }: { guard?: ReactNode }) {
  const { t } = useTranslation()
  return (
    <>
      <StepHead title={t("Koruma")} body={t("Kişisel verilerin modele ulaşmadan maskelenmesi (KVKK).")} />
      {guard ?? (
        <p className="text-sm text-muted-foreground">
          {t("Koruma kuralları kurum genelinde, Koruma kuralları ekranından yönetilir.")}
        </p>
      )}
    </>
  )
}
