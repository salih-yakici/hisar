/** Bağlantının kimlik bilgisini yenile (sır yalnızca gönderilir, gösterilmez). */
import { zodResolver } from "@hookform/resolvers/zod"
import { useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { applyServerError } from "@/lib/form-errors"
import { useMcpCatalog, useUpdateCredentials } from "../../hooks/use-mcp"
import { mcpCredentialsSchemaFor, secretOf, type McpCredentialsForm } from "../../schemas"
import type { McpConnection } from "../../types"
import { InlineError } from "@/components/shared/inline-error"

/** Kimlik bilgisini yenile (anahtar yanlış girildi ya da süresi doldu): bağlantı ve ayarları korunur. */
export function CredentialsForm({ connection, onDone }: { connection: McpConnection; onDone: () => void }) {
  const { t } = useTranslation()
  const catalog = useMcpCatalog()
  const card = catalog.data?.find((c) => c.slug === connection.catalog_slug) ?? null
  const fixed = card && card.auth !== "oauth" ? card.auth : null
  const schema = mcpCredentialsSchemaFor(fixed)
  const form = useForm<McpCredentialsForm>({
    resolver: zodResolver(schema),
    defaultValues: { auth: "bearer", user: "", secret: "" },
  })
  const values = useWatch({ control: form.control }) as McpCredentialsForm
  const { errors } = form.formState
  const kind = fixed ?? values.auth
  const save = useUpdateCredentials()

  const submit = form.handleSubmit(async (v) => {
    try {
      await save.mutateAsync({
        id: connection.id,
        auth: card ? undefined : v.auth,
        secret: secretOf(fixed ?? v.auth, v.user, v.secret),
      })
    } catch (error) {
      applyServerError(form, error, { mcp_auth_failed: "secret" }, ["auth", "secret"])
      return
    }
    toast.success(t("Kimlik bilgisi güncellendi."))
    onDone()
  })

  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{t("{{name}} kimlik bilgisi", { name: connection.name })}</DialogTitle>
        <DialogDescription>
          {t("Yeni anahtar yalnızca model geçidinde şifreli saklanır; bağlantı, araçlar ve asistan ayarları korunur.")}
        </DialogDescription>
      </DialogHeader>
      {!card && (
        <FormField id="mcp-k-type" label={t("Kimlik doğrulama")}>
          {(aria) => (
            <NativeSelect id="mcp-k-type" {...aria} {...form.register("auth")}>
              <NativeSelectOption value="bearer">{t("Bearer belirteci")}</NativeSelectOption>
              <NativeSelectOption value="api_key">{t("API anahtarı (X-API-Key)")}</NativeSelectOption>
              <NativeSelectOption value="none">{t("Yok")}</NativeSelectOption>
            </NativeSelect>
          )}
        </FormField>
      )}
      {kind === "basic" && (
        <FormField id="mcp-k-user" label={t("E-posta (kullanıcı adı)")} error={errors.user?.message}>
          {(aria) => (
            <Input
              id="mcp-k-user"
              {...aria}
              type="email"
              autoComplete="off"
              spellCheck={false}
              maxLength={200}
              {...form.register("user")}
            />
          )}
        </FormField>
      )}
      {kind !== "none" && (
        <FormField
          id="mcp-k-token"
          label={kind === "api_key" || kind === "basic" ? t("API anahtarı") : t("Belirteç")}
          error={errors.secret?.message}
        >
          {(aria) => (
            <Input id="mcp-k-token" {...aria} type="password" autoComplete="off" {...form.register("secret")} />
          )}
        </FormField>
      )}
      {errors.root && <InlineError>{errors.root.message}</InlineError>}
      <Button type="submit" disabled={save.isPending || !schema.safeParse(values).success}>
        {save.isPending ? t("Kaydediliyor…") : t("Kimlik bilgisini kaydet")}
      </Button>
    </form>
  )
}
