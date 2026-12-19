/** Skill düzenleyici alanları (ADR-045): tür, gövde (SKILL.md), ek dosyalar. */
import { Controller, useFieldArray, useWatch } from "react-hook-form"
import type { UseFormReturn } from "react-hook-form"
import { CheckIcon, PlusIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { TOOL_SCOPES, bodyMaxOf } from "@/features/skills/schemas"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import type { SkillValues } from "@/features/skills/schemas"
import { InlineError } from "@/components/shared/inline-error"
import { formatNumber } from "@/lib/format"
import { skillInTool_scopeValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"

type Form = UseFormReturn<SkillValues>
const SCOPE_LABELS = enumMap(skillInTool_scopeValues)<string>({
  documents: k("Belgeler"),
  code: k("Kod çalıştırma ve dosya üretimi"),
  browser: k("Web tarayıcısı (okuma)"),
  browser_write: k("Web tarayıcısı (onaylı yazma)"),
  connections: k("Bağlı sistemler (okuma)"),
  connections_write: k("Bağlı sistemler (onaylı yazma)"),
})
export function KindPicker({ form, locked }: { form: Form; locked: boolean }) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const kind = useWatch({ control: form.control, name: "kind" })
  const options = [
    {
      value: "task" as const,
      label: t("Görev"),
      help: t("Bir işin nasıl yapılacağı (kurallar, adımlar, örnekler). Asistan gerektiğinde yükler; uzun olabilir."),
    },
    {
      value: "format" as const,
      label: t("Biçim"),
      help: t("Kısa üslup yönergesi. Talimata her zaman eklenir; en çok {{max}} karakter, ek dosya yok.", {
        max: formatNumber(limits.skill_format_body_max_chars),
      }),
    },
  ]
  return (
    <div className="flex flex-col gap-2">
      <span className="text-sm leading-none font-medium" id="sk-kind">
        {t("Tür")}
      </span>
      <div className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-labelledby="sk-kind">
        {options.map((o) => (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={kind === o.value}
            disabled={locked && kind !== o.value}
            onClick={() => form.setValue("kind", o.value, { shouldDirty: true, shouldValidate: true })}
            className={cn(
              "flex flex-col gap-1 rounded-lg border p-3 text-left transition-[border-color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 disabled:cursor-not-allowed disabled:opacity-50",
              kind === o.value ? "border-primary ring-1 ring-primary" : "hover:border-border-strong"
            )}
          >
            <span className="flex items-center gap-1.5 text-sm font-medium">
              {kind === o.value && <CheckIcon aria-hidden className="size-4 text-primary" />}
              {o.label}
            </span>
            <span className="text-xs text-muted-foreground">{o.help}</span>
          </button>
        ))}
      </div>
      {locked && <p className="text-xs text-muted-foreground">{t("Yayınlanmış skill'in türü değişmez.")}</p>}
    </div>
  )
}
export function BodyField({ form }: { form: Form }) {
  const { t } = useTranslation()
  const kind = useWatch({ control: form.control, name: "kind" })
  const body = useWatch({ control: form.control, name: "body" }) ?? ""
  const max = bodyMaxOf(kind, useTenantLimits())
  return (
    <FormField
      id="sk-body"
      label={t("Yönerge")}
      error={form.formState.errors.body?.message}
      help={
        <span className={cn(body.length > max && "text-destructive")}>
          {t("{{count}} / {{max}} karakter · Markdown kullanabilirsin (başlık, madde, tablo).", {
            count: body.length,
            max,
          })}
        </span>
      }
    >
      {(aria) => (
        <Textarea
          id="sk-body"
          rows={kind === "format" ? 4 : 14}
          className="font-mono text-label"
          {...aria}
          {...form.register("body")}
          placeholder={
            kind === "format"
              ? t("ör. Cevaplarını resmi bir dille ve “siz” hitabıyla yaz.")
              : t("Ne zaman kullanılır, adımlar, kurallar, örnekler… (Markdown başlıklarıyla)")
          }
        />
      )}
    </FormField>
  )
}
export function ToolScopeField({ form }: { form: Form }) {
  const { t } = useTranslation()
  const kind = useWatch({ control: form.control, name: "kind" })
  if (kind === "format") return null
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="text-sm font-medium">{t("Alt görevde görebileceği araçlar")}</legend>
      <p className="text-label text-muted-foreground">
        {t(
          "Asistan bu skill'le alt görev açtığında alt ajan yalnızca seçtiğin araç gruplarını görür; asistanda olmayan araç eklenmez. Hiçbiri seçili değilse okuma araçları."
        )}
      </p>
      <Controller
        control={form.control}
        name="tool_scope"
        render={({ field }) => (
          <div className="grid gap-2 sm:grid-cols-2">
            {TOOL_SCOPES.map((scope) => (
              <label key={scope} className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  className="size-4 accent-[var(--primary)]"
                  checked={field.value.includes(scope)}
                  onChange={(e) =>
                    field.onChange(e.target.checked ? [...field.value, scope] : field.value.filter((v) => v !== scope))
                  }
                />
                {t(SCOPE_LABELS[scope])}
              </label>
            ))}
          </div>
        )}
      />
    </fieldset>
  )
}
export function FilesField({ form }: { form: Form }) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const kind = useWatch({ control: form.control, name: "kind" })
  const files = useFieldArray({ control: form.control, name: "files" })
  const errors = form.formState.errors.files
  if (kind === "format" && files.fields.length === 0) return null
  return (
    <section className="flex flex-col gap-3" aria-labelledby="sk-files">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id="sk-files" className="text-sm font-medium">
            {t("Ek dosyalar (isteğe bağlı)")}
          </h2>
          <p className="text-xs text-muted-foreground">
            {t(
              "Uzun örnekler, kontrol listeleri, şablonlar. Yönergede adını geçir; asistan gerektiğinde okur. Betikler sandbox gelene kadar çalıştırılmaz."
            )}
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={kind === "format" || files.fields.length >= limits.skill_files_max}
          onClick={() => files.append({ path: `references/dosya-${files.fields.length + 1}.md`, text: "" })}
        >
          <PlusIcon aria-hidden /> {t("Dosya ekle")}
        </Button>
      </div>
      {errors?.message && <InlineError className="text-xs">{t(errors.message)}</InlineError>}
      {files.fields.map((field, i) => (
        <div key={field.id} className="flex flex-col gap-2 rounded-lg border p-3">
          <div className="flex items-end gap-2">
            <div className="min-w-0 flex-1">
              <FormField id={`sk-file-${i}`} label={t("Yol")} error={errors?.[i]?.path?.message}>
                {(aria) => (
                  <Input
                    id={`sk-file-${i}`}
                    className="font-mono text-label"
                    {...aria}
                    {...form.register(`files.${i}.path`)}
                  />
                )}
              </FormField>
            </div>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label={t("Dosyayı kaldır")}
              onClick={() => files.remove(i)}
            >
              <Trash2Icon aria-hidden />
            </Button>
          </div>
          <Label htmlFor={`sk-file-text-${i}`} className="sr-only">
            {t("İçerik")}
          </Label>
          <Textarea
            id={`sk-file-text-${i}`}
            rows={6}
            className="font-mono text-label"
            {...form.register(`files.${i}.text`)}
          />
        </div>
      ))}
    </section>
  )
}
