/** Bağlantının kimlik bilgisini yenile (sır yalnızca gönderilir, gösterilmez). */
import { useState } from "react"
import type { FormEvent } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { errorMessage } from "@/lib/errors"
import { useMcpCatalog, useSaveCredentials } from "../../hooks/use-mcp"
import type { McpConnection } from "../../types"

/** Kimlik bilgisini yenile (anahtar yanlış girildi ya da süresi doldu): bağlantı ve ayarları korunur. */
export function CredentialsForm({ connection, onDone }: { connection: McpConnection; onDone: () => void }) {
  const { t } = useTranslation()
  const catalog = useMcpCatalog()
  const card = catalog.data?.find((c) => c.slug === connection.catalog_slug) ?? null
  const [auth, setAuth] = useState<"none" | "bearer" | "api_key" | "basic">("bearer")
  const kind = card && card.auth !== "oauth" ? card.auth : auth
  const [user, setUser] = useState("")
  const [secret, setSecret] = useState("")
  const save = useSaveCredentials()

  async function submit(e: FormEvent) {
    e.preventDefault()
    try {
      await save.mutateAsync({
        id: connection.id,
        auth: card ? undefined : auth,
        secret: kind === "none" ? null : kind === "basic" ? `${user.trim()}:${secret.trim()}` : secret.trim(),
      })
    } catch {
      return
    }
    toast.success(t("Kimlik bilgisi güncellendi."))
    onDone()
  }

  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{t("{{name}} kimlik bilgisi", { name: connection.name })}</DialogTitle>
        <DialogDescription>
          {t("Yeni anahtar yalnızca model geçidinde şifreli saklanır; bağlantı, araçlar ve asistan ayarları korunur.")}
        </DialogDescription>
      </DialogHeader>
      {!card && (
        <FormField id="mcp-k-tur" label={t("Kimlik doğrulama")}>
          {(aria) => (
            <NativeSelect
              id="mcp-k-tur"
              {...aria}
              value={auth}
              onChange={(e) => setAuth(e.target.value as typeof auth)}
            >
              <NativeSelectOption value="bearer">{t("Bearer belirteci")}</NativeSelectOption>
              <NativeSelectOption value="api_key">{t("API anahtarı (X-API-Key)")}</NativeSelectOption>
              <NativeSelectOption value="none">{t("Yok")}</NativeSelectOption>
            </NativeSelect>
          )}
        </FormField>
      )}
      {kind === "basic" && (
        <FormField id="mcp-k-kullanici" label={t("E-posta (kullanıcı adı)")}>
          {(aria) => (
            <Input
              id="mcp-k-kullanici"
              {...aria}
              type="email"
              autoComplete="off"
              spellCheck={false}
              value={user}
              maxLength={200}
              onChange={(e) => setUser(e.target.value)}
            />
          )}
        </FormField>
      )}
      {kind !== "none" && (
        <FormField
          id="mcp-k-belirtec"
          label={kind === "api_key" || kind === "basic" ? t("API anahtarı") : t("Belirteç")}
        >
          {(aria) => (
            <Input
              id="mcp-k-belirtec"
              {...aria}
              type="password"
              autoComplete="off"
              value={secret}
              onChange={(e) => setSecret(e.target.value)}
            />
          )}
        </FormField>
      )}
      {save.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(save.error)}
        </p>
      )}
      <Button
        type="submit"
        disabled={
          save.isPending || (kind !== "none" && !secret.trim()) || (kind === "basic" && !/^[^:\s]+$/.test(user.trim()))
        }
      >
        {save.isPending ? t("Kaydediliyor…") : t("Kimlik bilgisini kaydet")}
      </Button>
    </form>
  )
}
