/** REST API bağla (ADR-051, ARC): ad, adres ve kimlik; uçlar sonra tek tek eklenir ya da OpenAPI belgesinden seçilir. */
import { useId, useState } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { BracesIcon, PencilLineIcon } from "lucide-react"
import type { LucideIcon } from "lucide-react"
import { useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { cn } from "cn"
import { toast } from "sonner"

import { FormField } from "@/components/shared/form-field"
import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { AuthFields } from "@/features/mcp/components/api-connection/auth-fields"
import { specSource, SpecSource } from "@/features/mcp/components/api-connection/spec-source"
import { type ReportDirty, useReportDirty } from "@/features/mcp/hooks/use-discard-guard"
import { useConnectApi } from "@/features/mcp/hooks/use-mcp"
import { type ApiConnectFormValues, apiConnectSchema } from "@/features/mcp/schemas"
import type { ApiKind, ApiPreview, McpConnection } from "@/features/mcp/types"
import { useIdempotencyKey } from "@/hooks/use-idempotency-key"
import { applyServerError } from "@/lib/form-errors"

export function ApiConnectForm({
  onDone,
  onDirty,
}: {
  onDone: (connection: McpConnection) => void
  onDirty?: ReportDirty
}) {
  const { t } = useTranslation()
  const uid = useId()
  const connect = useConnectApi()
  const idempotency = useIdempotencyKey()
  const form = useForm<ApiConnectFormValues>({
    resolver: zodResolver(apiConnectSchema),
    defaultValues: {
      name: "",
      base_url: "",
      auth: "api_key_header",
      auth_name: "",
      secret: "",
      source: "manual",
      spec_url: "",
      spec_text: "",
      context: "",
      selected: [],
    },
  })
  const values = useWatch({ control: form.control, compute: (v) => v })
  const { errors, isDirty } = form.formState
  useReportDirty(isDirty, onDirty)
  const manual = values.source === "manual"
  const [preview, setPreview] = useState<ApiPreview | null>(null)
  const [kinds, setKinds] = useState<Record<string, ApiKind>>({})

  const submit = form.handleSubmit(async (v) => {
    let created: McpConnection
    try {
      created = await connect.mutateAsync({
        idempotencyKey: idempotency.key,
        name: v.name,
        base_url: v.base_url,
        auth: v.auth,
        auth_name: v.auth_name || null,
        secret: v.secret || null,
        source: v.source === "manual" ? { kind: "manual", operations: [] } : specSource(v),
        selected: v.source === "manual" ? null : v.selected,
        kinds: v.source === "manual" ? {} : kinds,
        context: v.context || null,
      })
    } catch (error) {
      idempotency.afterError(error)
      const fields = ["name", "base_url", "auth_name", "secret", "context"] as const
      applyServerError(form, error, { mcp_connection_exists: "name" }, fields)
      return
    }
    toast.success(
      created.provision_status === "provisioning"
        ? t("Bağlantı kuruluyor; hazır olunca listede durumu güncellenir.")
        : v.source === "manual"
          ? t("REST API kaydedildi. Şimdi uçlarını ekle; operatör onayından sonra asistanlara açılır.")
          : t("REST API bağlandı; operatör onayından sonra araçlarını açabilirsin.")
    )
    onDone(created)
  })

  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4" noValidate>
      <DialogHeader>
        <DialogTitle>{t("REST API bağla")}</DialogTitle>
        <DialogDescription>
          {t(
            "Her uç asistanlar için bir araç olur: GET okuma, POST / PUT / PATCH onaylı yazma; DELETE açılamaz. İstekler yalnızca senin girdiğin temel adrese, çıkış vekilinden gider."
          )}
        </DialogDescription>
      </DialogHeader>

      <FormField id={`${uid}-name`} label={t("Bağlantı adı")} error={errors.name?.message}>
        {(aria) => (
          <Input
            id={`${uid}-name`}
            maxLength={60}
            placeholder={t("Ör. Depo stok API")}
            {...aria}
            {...form.register("name")}
          />
        )}
      </FormField>
      <FormField
        id={`${uid}-base`}
        label={t("Temel adres")}
        error={errors.base_url?.message}
        help={t("İstekler yalnızca bu adrese gider. HTTPS olmalı; sonradan değiştirilemez.")}
      >
        {(aria) => (
          <Input
            id={`${uid}-base`}
            placeholder="https://api.firma.com.tr/v1"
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
          if (next.auth) form.setValue("auth", next.auth, { shouldDirty: true })
          if (next.name !== undefined) form.setValue("auth_name", next.name, { shouldDirty: true })
          if (next.secret !== undefined) form.setValue("secret", next.secret, { shouldDirty: true })
        }}
        errors={{ name: errors.auth_name?.message, secret: errors.secret?.message }}
      />

      <fieldset className="flex min-w-0 flex-col gap-3">
        <legend className="mb-2 text-sm font-medium">{t("Uçlar")}</legend>
        <div className="grid gap-2 sm:grid-cols-2">
          <SourceChoice
            icon={PencilLineIcon}
            title={t("Kendim ekleyeceğim")}
            body={t("API kaydolunca uçları tek tek eklersin.")}
            name={`${uid}-uclar`}
            checked={manual}
            onSelect={() => form.setValue("source", "manual")}
          />
          <SourceChoice
            icon={BracesIcon}
            title={t("OpenAPI belgem var")}
            body={t("Uçlar belgeden gelir; istediklerini seçersin.")}
            name={`${uid}-uclar`}
            checked={!manual}
            onSelect={() => form.setValue("source", "url")}
          />
        </div>
        {!manual && (
          <SpecSource form={form} preview={preview} onPreview={setPreview} kinds={kinds} onKinds={setKinds} />
        )}
      </fieldset>

      <FormField
        id={`${uid}-ctx`}
        label={t("Bağlantı bilgisi (isteğe bağlı)")}
        error={errors.context?.message}
        help={t("Asistanlara verilir: hangi sistem, hangi kurallar. Ör. “Personel numarası 4 hanelidir.”")}
      >
        {(aria) => <Textarea id={`${uid}-ctx`} rows={2} maxLength={1000} {...aria} {...form.register("context")} />}
      </FormField>
      {errors.root && <InlineError>{errors.root.message}</InlineError>}
      <Button type="submit" disabled={connect.isPending}>
        {connect.isPending ? t("Bağlanıyor…") : t("Bağla")}
      </Button>
    </form>
  )
}

function SourceChoice({
  icon: Icon,
  title,
  body,
  name,
  checked,
  onSelect,
}: {
  icon: LucideIcon
  title: string
  body: string
  name: string
  checked: boolean
  onSelect: () => void
}) {
  return (
    <label
      className={cn(
        "flex cursor-pointer items-start gap-3 rounded-xl border p-3 has-focus-visible:ring-3 has-focus-visible:ring-ring/50",
        checked && "border-primary bg-primary/5"
      )}
    >
      <input type="radio" name={name} className="sr-only" checked={checked} onChange={onSelect} />
      <Icon aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
      <span className="flex min-w-0 flex-col gap-0.5">
        <span className="text-sm font-medium">{title}</span>
        <span className="text-label text-muted-foreground">{body}</span>
      </span>
    </label>
  )
}
