import { useState } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { useForm } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { useSaveTemplateDraft } from "../hooks"
import { templateFormSchema, templateFormValues, toTemplateDocument, type TemplateFormInput } from "../schemas"
import type { OpsTemplateDetail } from "../types"

/** Şablon taslağı (SK): form (kart alanları + talimat) ya da tam YAML (dosya yükle / yapıştır). Kaydetmek yayımlamaz;
 * yayındaki sürüm "Yayımla"ya kadar değişmez. `template` yoksa yeni şablon (kısa ad formda ya da YAML'da). */
export function TemplateDraftEditor({
  template,
  onSaved,
}: {
  template?: OpsTemplateDetail
  onSaved?: (saved: OpsTemplateDetail) => void
}) {
  const { t } = useTranslation()
  const save = useSaveTemplateDraft()
  const done = (saved: OpsTemplateDetail) => {
    toast.success(t("Taslak kaydedildi. Kurumlar yayımlayana kadar görmez."))
    onSaved?.(saved)
  }
  return (
    <section aria-labelledby="draft-title" className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex flex-col gap-1">
        <h2 id="draft-title" className="text-base font-semibold">
          {t("Taslak")}
        </h2>
        <p className="text-[13px] text-muted-foreground">
          {t("Model, araçlar ve skill'ler YAML sekmesinden değişir. Kaydetmek yayımlamaz.")}
        </p>
      </div>
      <Tabs defaultValue={template ? "form" : "yaml"} className="min-w-0">
        <TabsList>
          <TabsTrigger value="yaml">{t("YAML")}</TabsTrigger>
          <TabsTrigger value="form">{t("Form")}</TabsTrigger>
        </TabsList>
        <TabsContent value="yaml" className="min-w-0 pt-3">
          <YamlEditor
            initial={template?.draft_yaml ?? ""}
            pending={save.isPending}
            onSave={(yaml) => save.mutate({ yaml }, { onSuccess: done })}
          />
        </TabsContent>
        <TabsContent value="form" className="min-w-0 pt-3">
          <CardForm
            template={template}
            pending={save.isPending}
            onSave={(document) => save.mutate({ document }, { onSuccess: done })}
          />
        </TabsContent>
      </Tabs>
      {save.isError && (
        <p role="alert" className="text-sm break-words text-destructive">
          {errorMessage(save.error)}
        </p>
      )}
    </section>
  )
}

function YamlEditor({
  initial,
  pending,
  onSave,
}: {
  initial: string
  pending: boolean
  onSave: (yaml: string) => void
}) {
  const { t } = useTranslation()
  const [text, setText] = useState(initial)
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault()
        if (text.trim()) onSave(text)
      }}
    >
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="template-file">{t("YAML dosyası")}</Label>
        <Input
          id="template-file"
          type="file"
          accept=".yaml,.yml,text/yaml"
          aria-describedby="template-file-help"
          onChange={async (e) => {
            const file = e.target.files?.[0]
            if (file) setText(await file.text())
          }}
        />
        <p id="template-file-help" className="text-xs text-muted-foreground">
          {t("Asistan sayfasındaki “Şablon olarak dışa aktar” dosyası olduğu gibi yüklenir.")}
        </p>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="template-yaml">{t("İçerik")}</Label>
        <Textarea
          id="template-yaml"
          value={text}
          onChange={(e) => setText(e.target.value)}
          spellCheck={false}
          translate="no"
          className="min-h-72 font-mono text-[13px]"
          placeholder={"slug: satin-alma\nname: Satın alma asistanı\ndescription: …\nmodel: strong\nsystem_prompt: …"}
        />
      </div>
      <div>
        <Button type="submit" disabled={pending || !text.trim() || text === initial}>
          {pending ? t("Kaydediliyor…") : t("Taslağı kaydet")}
        </Button>
      </div>
    </form>
  )
}

function CardForm({
  template,
  pending,
  onSave,
}: {
  template?: OpsTemplateDetail
  pending: boolean
  onSave: (document: Record<string, unknown>) => void
}) {
  const { t } = useTranslation()
  const form = useForm<TemplateFormInput>({
    resolver: zodResolver(templateFormSchema),
    values: templateFormValues(template?.draft),
  })
  const { errors, isDirty } = form.formState
  return (
    <form
      noValidate
      className="flex flex-col gap-4"
      onSubmit={form.handleSubmit((v) => onSave(toTemplateDocument(template?.draft, v)))}
    >
      <div className="grid gap-4 sm:grid-cols-2">
        <FormField
          id="template-short-name"
          label={t("Kısa ad")}
          error={errors.slug?.message}
          help={template ? t("Yayımlanan şablonun kısa adı değişmez.") : t("Kurumlar kataloğunda bu adla görür.")}
        >
          {(aria) => (
            <Input
              id="template-short-name"
              readOnly={!!template}
              autoComplete="off"
              spellCheck={false}
              translate="no"
              {...aria}
              {...form.register("slug")}
            />
          )}
        </FormField>
        <FormField
          id="template-category"
          label={t("Kategori")}
          error={errors.category?.message}
          help={t("Boş: Genel.")}
        >
          {(aria) => <Input id="template-category" autoComplete="off" {...aria} {...form.register("category")} />}
        </FormField>
      </div>
      <FormField id="template-name" label={t("Ad")} error={errors.name?.message}>
        {(aria) => <Input id="template-name" autoComplete="off" {...aria} {...form.register("name")} />}
      </FormField>
      <FormField id="template-description" label={t("Açıklama")} error={errors.description?.message}>
        {(aria) => (
          <Textarea id="template-description" className="min-h-20" {...aria} {...form.register("description")} />
        )}
      </FormField>
      <FormField
        id="template-questions"
        label={t("Örnek sorular")}
        error={errors.example_questions?.message}
        help={t("Her satıra bir soru.")}
      >
        {(aria) => (
          <Textarea id="template-questions" className="min-h-20" {...aria} {...form.register("example_questions")} />
        )}
      </FormField>
      <FormField id="template-instructions" label={t("Talimat")} error={errors.system_prompt?.message}>
        {(aria) => (
          <Textarea id="template-instructions" className="min-h-40" {...aria} {...form.register("system_prompt")} />
        )}
      </FormField>
      <div>
        <Button type="submit" disabled={pending || !isDirty}>
          {pending ? t("Kaydediliyor…") : t("Taslağı kaydet")}
        </Button>
      </div>
    </form>
  )
}
