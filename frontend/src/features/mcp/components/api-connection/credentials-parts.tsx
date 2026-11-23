/** REST bağlantısının kimlik bilgisini yenile ve okuma işlemini dene. */
import { useId } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { applyServerError } from "@/lib/form-errors"
import { useApiDetail, useUpdateApiCredentials, useTryApi } from "@/features/mcp/hooks/use-mcp"
import {
  apiCredentialsSchema,
  apiTrySchema,
  jsonObject,
  type ApiCredentialsFormValues,
  type ApiTryFormValues,
} from "@/features/mcp/schemas"
import type { McpConnection } from "@/features/mcp/types"
import { AuthFields } from "@/features/mcp/components/api-connection/auth-fields"
import { InlineError } from "@/components/shared/inline-error"

export function ApiCredentialsForm({ connection, onDone }: { connection: McpConnection; onDone: () => void }) {
  const { t } = useTranslation()
  const detail = useApiDetail(connection.id)
  const save = useUpdateApiCredentials()
  const form = useForm<ApiCredentialsFormValues>({
    resolver: zodResolver(apiCredentialsSchema),
    defaultValues: { auth: "api_key_header", auth_name: "", secret: "" },
    // Kayıtlı kimlik türü ve ad gelince forma girer; kullanıcının değiştirdiği alan korunur
    values: detail.data && { auth: detail.data.auth, auth_name: detail.data.auth_name ?? "", secret: "" },
    resetOptions: { keepDirtyValues: true },
  })
  const current = useWatch({ control: form.control }) as ApiCredentialsFormValues
  const { errors } = form.formState
  const submit = form.handleSubmit(async (v) => {
    try {
      await save.mutateAsync({
        id: connection.id,
        auth: v.auth,
        auth_name: v.auth_name || null,
        secret: v.secret || null,
      })
    } catch (error) {
      applyServerError(form, error, {}, ["auth", "auth_name", "secret"])
      return
    }
    toast.success(t("Kimlik bilgisi güncellendi."))
    onDone()
  })
  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4" noValidate>
      <DialogHeader>
        <DialogTitle>{t("{{name}} kimlik bilgisi", { name: connection.name })}</DialogTitle>
        <DialogDescription>{t("Yeni anahtar hemen geçerli olur; eski anahtar silinir.")}</DialogDescription>
      </DialogHeader>
      <AuthFields
        auth={current.auth}
        name={current.auth_name}
        secret={current.secret}
        onChange={(next) => {
          const dirty = { shouldDirty: true }
          if (next.auth) form.setValue("auth", next.auth, dirty)
          if (next.name !== undefined) form.setValue("auth_name", next.name, dirty)
          if (next.secret !== undefined) form.setValue("secret", next.secret, dirty)
        }}
        errors={{ name: errors.auth_name?.message, secret: errors.secret?.message }}
      />
      {errors.root && <InlineError>{errors.root.message}</InlineError>}
      <Button type="submit" disabled={save.isPending || detail.isPending}>
        {save.isPending ? t("Kaydediliyor…") : t("Kaydet")}
      </Button>
    </form>
  )
}

/** Okuma işlemini örnek girdiyle dene: gerçek sisteme köprü ve çıkış vekiliyle gider; yanıt loglanmaz. */
export function ApiTryForm({ connection }: { connection: McpConnection }) {
  const { t } = useTranslation()
  const uid = useId()
  const detail = useApiDetail(connection.id)
  const run = useTryApi()
  const reads = (detail.data?.operations ?? []).filter((o) => o.kind === "read")
  const form = useForm<ApiTryFormValues>({
    resolver: zodResolver(apiTrySchema),
    defaultValues: { name: "", args: "{}" },
    mode: "onChange",
  })
  const values = useWatch({ control: form.control }) as ApiTryFormValues
  const { errors } = form.formState
  const op = reads.find((o) => o.name === (values.name || reads[0]?.name))
  const ready = apiTrySchema.safeParse(values).success
  const submit = form.handleSubmit((v) => {
    const args = jsonObject(v.args)
    if (!op || !args) return
    run.mutate(
      { id: connection.id, name: op.name, args },
      { onError: (error) => applyServerError(form, error, { api_call_invalid: "args" }, ["args"]) }
    )
  })
  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4" noValidate>
      <DialogHeader>
        <DialogTitle>{t("{{name}}: dene", { name: connection.name })}</DialogTitle>
        <DialogDescription>
          {t("Bir okuma işlemini örnek girdiyle çalıştır; yanıtın başı burada görünür, hiçbir yere kaydedilmez.")}
        </DialogDescription>
      </DialogHeader>
      {reads.length === 0 ? (
        <p className="text-sm text-muted-foreground">{t("Bu bağlantıda okuma işlemi yok.")}</p>
      ) : (
        <>
          <FormField id={`${uid}-op`} label={t("İşlem")}>
            {(aria) => (
              <NativeSelect
                id={`${uid}-op`}
                value={op?.name ?? ""}
                onChange={(e) => {
                  form.setValue("name", e.target.value)
                  form.clearErrors()
                  run.reset()
                }}
                {...aria}
              >
                {reads.map((o) => (
                  <NativeSelectOption key={o.name} value={o.name}>
                    {o.name} — {o.method.toUpperCase()} {o.path}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
            )}
          </FormField>
          <FormField
            id={`${uid}-args`}
            label={t("Girdi (JSON)")}
            help={op?.params.length ? t("Parametreler: {{names}}", { names: op.params.join(", ") }) : undefined}
            error={errors.args?.message}
          >
            {(aria) => (
              <Textarea
                id={`${uid}-args`}
                rows={3}
                className="font-mono text-xs"
                {...aria}
                {...form.register("args")}
              />
            )}
          </FormField>
          <Button type="submit" className="self-start" disabled={!ready || !op || run.isPending}>
            {run.isPending ? t("Çalışıyor…") : t("Çalıştır")}
          </Button>
          <div aria-live="polite">
            {errors.root && <p className="text-sm text-destructive">{errors.root.message}</p>}
            {run.data && (
              <pre
                className={`max-h-64 overflow-auto rounded-lg border p-3 font-mono text-xs whitespace-pre-wrap ${run.data.is_error ? "border-destructive/40 text-destructive" : "bg-secondary/40"}`}
                translate="no"
              >
                {run.data.text}
              </pre>
            )}
          </div>
        </>
      )}
    </form>
  )
}
