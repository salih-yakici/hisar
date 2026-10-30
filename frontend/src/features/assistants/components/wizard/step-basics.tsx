/** Sihirbaz adımları: temel bilgiler ve bilgi tabanı (koleksiyonlar). */
import type { ReactNode } from "react"
import { Controller, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { AssistantArt } from "@/components/shared/assistant-art"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { useCollectionChoices } from "../../hooks/use-assistants"
import type { Template } from "../../types"
import { CollectionPicker } from "../collection-picker"
import { StepHead } from "./parts"
import type { Form } from "./parts"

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
        id="wz-groups"
        label={t("Kimler kullanabilir")}
        error={errors.allowed_groups?.message}
        help={t(
          "Boş bırakırsan kurumundaki herkes kullanır. Grup yazarsan (örnek: finans, ik) yalnızca o gruplardakiler ve yöneticiler görür ve sohbet eder; gruba açık asistan API'den çağrılamaz. Yayın beklemeden geçerli olur."
        )}
      >
        {(aria) => (
          <Input
            id="wz-groups"
            autoComplete="off"
            spellCheck={false}
            translate="no"
            className="font-mono"
            placeholder={t("herkes")}
            {...aria}
            {...form.register("allowed_groups")}
          />
        )}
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
  const collections = useCollectionChoices()
  const { t } = useTranslation()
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
    </>
  )
}
