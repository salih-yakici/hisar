/** Sihirbaz adımları: temel bilgiler ve bilgi tabanı (koleksiyonlar; belge araçları ve arama kipi, ATA K1). */
import type { ReactNode } from "react"
import { Controller, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { AssistantArt } from "@/components/shared/assistant-art"
import { CollectionPicker } from "@/components/shared/collection-picker"
import { InlineError } from "@/components/shared/inline-error"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { useCollectionChoices } from "@/lib/collections/hooks"
import type { Template } from "../../types"
import { DocumentTools } from "@/features/assistants/components/wizard/document-tools"
import { StepHead } from "@/features/assistants/components/wizard/wizard-parts"
import type { Form } from "@/features/assistants/components/wizard/wizard-parts"

export function StepBasics({
  form,
  editing,
  templates,
  avatar,
  onChangeStart,
}: {
  form: Form
  editing: boolean
  templates: Template[]
  avatar?: ReactNode
  onChangeStart?: () => void
}) {
  const { errors } = form.formState
  const selected = useWatch({ control: form.control, name: "template_slug" })
  const template = templates.find((x) => x.slug === selected)
  const { t } = useTranslation()
  return (
    <>
      <StepHead title={t("Temel bilgiler")} body={t("Asistanın adını ve açıklamasını belirle.")} />
      {!editing && (
        <div className="flex flex-wrap items-center gap-3 rounded-lg border bg-secondary/40 p-3">
          <span className="h-9 w-12 shrink-0 overflow-hidden rounded-md">
            <AssistantArt seed={template ? `template-${template.slug}` : "baslangic-bos"} />
          </span>
          <span className="flex min-w-0 flex-1 flex-col">
            <span className="text-xs text-muted-foreground">{t("Başlangıç")}</span>
            <span className="truncate text-sm font-medium">
              {template ? t("{{name}} şablonu", { name: template.name }) : t("Sıfırdan (boş asistan)")}
            </span>
          </span>
          {onChangeStart && (
            <Button type="button" variant="ghost" size="sm" onClick={onChangeStart}>
              {t("Değiştir")}
            </Button>
          )}
        </div>
      )}
      <FormField id="wz-name" label={t("Asistanın adı")} error={errors.name?.message}>
        {(aria) => <Input id="wz-name" autoComplete="off" {...aria} {...form.register("name")} />}
      </FormField>
      <FormField
        id="wz-desc"
        label={t("Açıklama (isteğe bağlı)")}
        error={errors.description?.message}
        help={t("Asistanlar listesinde ve kartta görünür.")}
      >
        {(aria) => <Textarea id="wz-desc" rows={2} {...aria} {...form.register("description")} />}
      </FormField>
      {avatar}
    </>
  )
}
export function StepKnowledge({ form }: { form: Form }) {
  // Koleksiyon seçicideki erişim grubu rozeti: API'den gelen istek bağlı koleksiyonun hepsinde arar; portal
  // kullanıcısı yalnızca kendi gruplarının gördüğünde.
  const collections = useCollectionChoices()
  const { t } = useTranslation()
  const error = form.formState.errors.collection_ids?.message
  return (
    <>
      <StepHead
        title={t("Bilgi tabanı")}
        body={t(
          "Asistan cevap verirken bu koleksiyonlarda arar. API'den gelen istek bağlı koleksiyonların hepsinde arar; portalda her kullanıcı yalnızca kendi gruplarının gördüğünde."
        )}
      />
      {collections.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : (
        <Controller
          control={form.control}
          name="collection_ids"
          render={({ field }) => (
            <CollectionPicker collections={collections.data ?? []} value={field.value} onChange={field.onChange} />
          )}
        />
      )}
      {error && (
        <InlineError data-invalid tabIndex={-1}>
          {t(error)}
        </InlineError>
      )}
      <DocumentTools form={form} />
    </>
  )
}
