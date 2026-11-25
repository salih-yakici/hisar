import { useId, useState } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { useForm, useWatch } from "react-hook-form"
import { FileUpIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { applyServerError } from "@/lib/form-errors"
import { useConnectApi, usePreviewApi } from "@/features/mcp/hooks/use-mcp"
import { apiConnectSchema, type ApiConnectFormValues } from "@/features/mcp/schemas"
import type { ApiKind, ApiManualOperation, ApiPreview, ApiSourceInput } from "@/features/mcp/types"
import { AuthFields } from "@/features/mcp/components/api-connection/auth-fields"
import { emptyOp, ManualOperations } from "@/features/mcp/components/api-connection/manual-operations"
import { OperationPicker } from "@/features/mcp/components/api-connection/operation-picker"
import { InlineError } from "@/components/shared/inline-error"

/** OpenAPI dosyasının üst sınırı. */
const SPEC_MAX_MB = 2

/** REST API bağla (ADR-051): OpenAPI (adres, dosya, metin) ya da elle uç → önizleme → seçim → bağla. */
export function ApiConnectForm({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation()
  const uid = useId()
  const preview = usePreviewApi()
  const connect = useConnectApi()
  const [requestKey] = useState(() => crypto.randomUUID()) // aynı formun tekrarı tek bağlantı (Idempotency-Key)
  const form = useForm<ApiConnectFormValues>({
    resolver: zodResolver(apiConnectSchema),
    defaultValues: {
      name: "",
      base_url: "",
      auth: "api_key_header",
      auth_name: "",
      secret: "",
      source: "url",
      spec_url: "",
      spec_text: "",
      context: "",
      selected: [],
    },
  })
  const values = useWatch({ control: form.control }) as ApiConnectFormValues
  const { errors } = form.formState
  const { source } = values
  const [manual, setManual] = useState<ApiManualOperation[]>([emptyOp()])
  const [result, setResult] = useState<ApiPreview | null>(null)
  const [kinds, setKinds] = useState<Record<string, ApiKind>>({})

  const sourceBody = (v: ApiConnectFormValues): ApiSourceInput =>
    v.source === "manual"
      ? { kind: "manual", operations: manual }
      : v.source === "url"
        ? { kind: "openapi", spec_url: v.spec_url.trim() }
        : { kind: "openapi", spec_text: v.spec_text }

  async function runPreview() {
    try {
      const r = await preview.mutateAsync(sourceBody(form.getValues()))
      setResult(r)
      form.setValue(
        "selected",
        r.operations.filter((o) => o.kind !== "destructive").map((o) => o.name)
      )
      setKinds({})
      if (!form.getValues("base_url") && r.servers.length) form.setValue("base_url", r.servers[0])
    } catch {
      setResult(null)
    }
  }

  const submit = form.handleSubmit(async (v) => {
    if (!result) return
    let created
    try {
      created = await connect.mutateAsync({
        idempotencyKey: requestKey,
        name: v.name,
        base_url: v.base_url,
        auth: v.auth,
        auth_name: v.auth_name || null,
        secret: v.secret || null,
        source: sourceBody(v),
        selected: v.selected,
        kinds,
        context: v.context || null,
      })
    } catch (error) {
      applyServerError(form, error, { mcp_connection_exists: "name" }, [
        "name",
        "base_url",
        "auth_name",
        "secret",
        "context",
      ])
      return
    }
    toast.success(
      created.provision_status === "provisioning"
        ? t("Bağlantı kuruluyor; hazır olunca listede durumu güncellenir.")
        : t("REST API bağlandı; operatör onayından sonra araçlarını açabilirsin.")
    )
    onDone()
  })

  /** Kaynak değişince önizleme düşer: seçim yeniden yapılır. */
  const sourceChanged = () => setResult(null)

  const readFile = (file: File | undefined) => {
    if (!file) return
    if (file.size > SPEC_MAX_MB * 1_000_000) {
      toast.error(t("Spec en çok {{max}} MB olabilir.", { max: SPEC_MAX_MB }))
      return
    }
    void file.text().then((text) => {
      form.setValue("spec_text", text)
      setResult(null)
    })
  }

  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4" noValidate>
      <DialogHeader>
        <DialogTitle>{t("REST API bağla")}</DialogTitle>
        <DialogDescription>
          {t(
            "Sisteminin OpenAPI (Swagger) belgesini ver ya da uçları elle tanımla. Her uç asistanlar için bir araç olur; GET okuma, POST/PUT/PATCH onaylı yazma, DELETE açılamaz. İstekler yalnızca senin girdiğin temel adrese, çıkış vekilinden gider."
          )}
        </DialogDescription>
      </DialogHeader>

      <FormField id={`${uid}-name`} label={t("Bağlantı adı")} error={errors.name?.message}>
        {(aria) => <Input id={`${uid}-name`} maxLength={60} {...aria} {...form.register("name")} />}
      </FormField>

      <fieldset className="flex min-w-0 flex-col gap-3">
        <legend className="mb-1 text-sm font-medium">{t("İşlemlerin kaynağı")}</legend>
        <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={t("İşlemlerin kaynağı")}>
          {(
            [
              ["url", t("OpenAPI adresi")],
              ["file", t("OpenAPI dosyası")],
              ["text", t("OpenAPI metni")],
              ["manual", t("Uçları elle tanımla")],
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
                className="font-mono text-xs"
                {...aria}
                {...form.register("spec_text", { onChange: sourceChanged })}
              />
            )}
          </FormField>
        )}
        {source === "manual" && (
          <ManualOperations
            ops={manual}
            onChange={(ops) => {
              setManual(ops)
              setResult(null)
            }}
          />
        )}
        <Button
          type="button"
          variant="outline"
          className="self-start"
          disabled={preview.isPending}
          onClick={() => void runPreview()}
        >
          {preview.isPending ? t("Okunuyor…") : t("İşlemleri göster")}
        </Button>
        {preview.isError && <InlineError error={preview.error} />}
      </fieldset>

      {result && (
        <OperationPicker
          preview={result}
          selected={values.selected}
          kinds={kinds}
          onSelected={(next) => form.setValue("selected", next, { shouldValidate: form.formState.isSubmitted })}
          onKind={(op, kind) => setKinds((cur) => ({ ...cur, [op]: kind }))}
        />
      )}

      {result && (
        <>
          <FormField
            id={`${uid}-base`}
            label={t("Temel adres")}
            error={errors.base_url?.message}
            help={t(
              "İstekler yalnızca bu adrese gider (spec'teki sunucu adresi kullanılmaz). Örnek: https://api.firma.com.tr/v1"
            )}
          >
            {(aria) => (
              <Input
                id={`${uid}-base`}
                placeholder="https://"
                maxLength={300}
                className="font-mono"
                translate="no"
                {...aria}
                {...form.register("base_url")}
              />
            )}
          </FormField>
          <AuthFields
            auth={values.auth}
            name={values.auth_name}
            secret={values.secret}
            onChange={(next) => {
              if (next.auth) form.setValue("auth", next.auth)
              if (next.name !== undefined) form.setValue("auth_name", next.name)
              if (next.secret !== undefined) form.setValue("secret", next.secret)
            }}
            errors={{ name: errors.auth_name?.message, secret: errors.secret?.message }}
          />
          <FormField
            id={`${uid}-ctx`}
            label={t("Bağlantı bilgisi (isteğe bağlı)")}
            error={errors.context?.message}
            help={t("Asistanlara verilir: hangi sistem, hangi kurallar. Ör. “Personel numarası 4 hanelidir.”")}
          >
            {(aria) => <Textarea id={`${uid}-ctx`} rows={2} maxLength={1000} {...aria} {...form.register("context")} />}
          </FormField>
          {errors.root && <InlineError>{errors.root.message}</InlineError>}
          <Button type="submit" disabled={connect.isPending || !apiConnectSchema.safeParse(values).success}>
            {connect.isPending ? t("Bağlanıyor…") : t("Bağla")}
          </Button>
        </>
      )}
    </form>
  )
}
