/** OpenAPI belgesi (ADR-051): adres, dosya ya da metin → işlemleri göster → seçim ve sınıf. */
import { useId } from "react"
import { FileUpIcon } from "lucide-react"
import { type UseFormReturn, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { FormField } from "@/components/shared/form-field"
import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { OperationPicker } from "@/features/mcp/components/api-connection/operation-picker"
import { usePreviewApi } from "@/features/mcp/hooks/use-mcp"
import type { ApiConnectFormValues } from "@/features/mcp/schemas"
import type { ApiKind, ApiPreview, ApiSourceInput } from "@/features/mcp/types"

/** OpenAPI dosyasının üst sınırı. */
const SPEC_MAX_MB = 2

export const specSource = (v: ApiConnectFormValues): ApiSourceInput =>
  v.source === "url" ? { kind: "openapi", spec_url: v.spec_url.trim() } : { kind: "openapi", spec_text: v.spec_text }

export function SpecSource({
  form,
  preview: result,
  onPreview,
  kinds,
  onKinds,
}: {
  form: UseFormReturn<ApiConnectFormValues>
  /** Okunan belge; kaynak değişince `null` */
  preview: ApiPreview | null
  onPreview: (preview: ApiPreview | null) => void
  kinds: Record<string, ApiKind>
  onKinds: (kinds: Record<string, ApiKind>) => void
}) {
  const { t } = useTranslation()
  const uid = useId()
  const preview = usePreviewApi()
  const values = useWatch({ control: form.control, compute: (v) => v })
  const { errors } = form.formState
  const { source } = values

  const runPreview = () =>
    preview.mutate(specSource(form.getValues()), {
      onSuccess: (r) => {
        onPreview(r)
        form.setValue(
          "selected",
          r.operations.filter((o) => o.kind !== "destructive").map((o) => o.name),
          { shouldValidate: form.formState.isSubmitted }
        )
        onKinds({})
        if (!form.getValues("base_url") && r.servers.length) form.setValue("base_url", r.servers[0])
      },
      onError: () => onPreview(null),
    })

  /** Kaynak değişince önizleme düşer: seçim yeniden yapılır. */
  const sourceChanged = () => {
    onPreview(null)
    form.setValue("selected", [])
  }

  const readFile = (file: File | undefined) => {
    if (!file) return
    if (file.size > SPEC_MAX_MB * 1_000_000) {
      toast.error(t("Spec en çok {{max}} MB olabilir.", { max: SPEC_MAX_MB }))
      return
    }
    void file.text().then((text) => {
      form.setValue("spec_text", text, { shouldDirty: true })
      sourceChanged()
    })
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={t("Belgenin kaynağı")}>
        {(
          [
            ["url", t("OpenAPI adresi")],
            ["file", t("OpenAPI dosyası")],
            ["text", t("OpenAPI metni")],
          ] as const
        ).map(([value, label]) => (
          <label key={value} className="flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-sm">
            <input
              type="radio"
              name={`${uid}-kaynak`}
              className="size-4 accent-[var(--primary)]"
              checked={source === value}
              onChange={() => {
                form.setValue("source", value)
                sourceChanged()
              }}
            />
            {label}
          </label>
        ))}
      </div>
      {source === "url" && (
        <FormField id={`${uid}-spec-url`} label={t("OpenAPI adresi")} error={errors.spec_url?.message}>
          {(aria) => (
            <Input
              id={`${uid}-spec-url`}
              placeholder="https://api.firma.com.tr/openapi.json"
              maxLength={500}
              className="font-mono"
              translate="no"
              {...aria}
              {...form.register("spec_url", { onChange: sourceChanged })}
            />
          )}
        </FormField>
      )}
      {source === "file" && (
        <label className="flex cursor-pointer items-center gap-2 self-start rounded-lg border border-dashed px-3 py-2 text-sm">
          <FileUpIcon aria-hidden className="size-4" />
          {values.spec_text ? t("Dosya yüklendi; değiştirmek için seç") : t("JSON ya da YAML dosyası seç")}
          <input
            type="file"
            accept=".json,.yaml,.yml,application/json,application/yaml"
            className="sr-only"
            onChange={(e) => readFile(e.target.files?.[0])}
          />
        </label>
      )}
      {source === "text" && (
        <FormField id={`${uid}-spec`} label={t("OpenAPI metni (JSON ya da YAML)")}>
          {(aria) => (
            <Textarea
              id={`${uid}-spec`}
              rows={6}
              className="font-mono md:text-xs"
              {...aria}
              {...form.register("spec_text", { onChange: sourceChanged })}
            />
          )}
        </FormField>
      )}
      <Button type="button" variant="outline" className="self-start" disabled={preview.isPending} onClick={runPreview}>
        {preview.isPending ? t("Okunuyor…") : t("İşlemleri göster")}
      </Button>
      {preview.isError && <InlineError error={preview.error} />}
      {result && (
        <OperationPicker
          preview={result}
          selected={values.selected}
          kinds={kinds}
          onSelected={(next) => form.setValue("selected", next, { shouldValidate: form.formState.isSubmitted })}
          onKind={(op, kind) => onKinds({ ...kinds, [op]: kind })}
        />
      )}
      {errors.selected?.message && <p className="text-xs text-destructive">{t(errors.selected.message)}</p>}
    </div>
  )
}
