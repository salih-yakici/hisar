import { useTranslation } from "react-i18next"

import { FormField } from "@/components/shared/form-field"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { IDENTITY_MAX, NAME_MAX, suggestIdentity } from "./draft"
import { StepActions, StepHead, type StepProps } from "./setup-parts"

export function StepIdentity({ form, org }: StepProps) {
  const { t } = useTranslation()
  const { errors } = form.formState
  /** Kimlik önerisine dokunulmadıysa yeni adla yenilenir; elle yazılan metin kalır */
  const rename = (name: string) => {
    if (form.getValues("identity") === suggestIdentity(org, form.getValues("name")))
      form.setValue("identity", suggestIdentity(org, name), { shouldDirty: true })
  }
  const name = form.register("name")
  return (
    <>
      <StepHead
        step={0}
        title={t("Asistanının adı ne olsun?")}
        lead={t("Çalışanların Sohbet'i açınca onunla konuşacak. Adını ve görevini kurumun belirler.")}
      />
      <FormField id="setup-name" label={t("Adı")} error={errors.name?.message}>
        {(aria) => (
          <Input
            id="setup-name"
            maxLength={NAME_MAX}
            autoComplete="off"
            placeholder={t("ör. Ada")}
            className="setup-field h-12"
            {...aria}
            {...name}
            onChange={(e) => {
              rename(e.target.value)
              void name.onChange(e)
            }}
          />
        )}
      </FormField>
      <FormField
        id="setup-identity"
        label={t("Kimliği ve görevi")}
        error={errors.identity?.message}
        help={t("Asistanın talimatına olduğu gibi yazılır. Sonra Ayarlar'dan değiştirebilirsin.")}
      >
        {(aria) => (
          <Textarea
            id="setup-identity"
            rows={3}
            maxLength={IDENTITY_MAX}
            className="setup-field min-h-24"
            {...aria}
            {...form.register("identity")}
          />
        )}
      </FormField>
      <StepActions next={t("Devam")} />
    </>
  )
}
