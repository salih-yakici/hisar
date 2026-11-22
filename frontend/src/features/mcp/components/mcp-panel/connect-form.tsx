/** MCP bağlantı formu (katalogdan ya da özel adres) ve bağlam alanı. */
import { useState } from "react"
import type { FormEvent } from "react"
import { Trans, useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { errorMessage } from "@/lib/errors"
import { useConnect } from "../../hooks/use-mcp"
import type { McpCard } from "../../types"
import { EMPTY_CLIENT, IdentityModeField, OAuthClientFields, clientBody } from "./identity-fields"
import type { IdentityMode, OAuthClientDraft } from "./identity-fields"

export function ConnectForm({ target, onDone }: { target: McpCard | "ozel"; onDone: () => void }) {
  const card = target === "ozel" ? null : target
  const [name, setName] = useState(card?.name ?? "")
  const [url, setUrl] = useState(card?.url ?? "")
  const [auth, setAuth] = useState<"none" | "bearer" | "api_key" | "basic">(
    card && card.auth !== "oauth" ? card.auth : "bearer"
  )
  const [secret, setSecret] = useState("")
  const [user, setUser] = useState("") // basic: kullanıcı adı (Atlassian'da e-posta)
  const [context, setContext] = useState("")
  const [accepted, setAccepted] = useState(false)
  const [mode, setMode] = useState<IdentityMode>("tenant")
  const [client, setClient] = useState<OAuthClientDraft>(EMPTY_CLIENT)
  const shared = mode !== "user" // kurum kimliği var mı (kurum / karma kip)
  const sentAuth = shared ? auth : "none"
  const connect = useConnect()
  const [requestKey] = useState(() => crypto.randomUUID()) // aynı formun tekrarı tek bağlantı (Idempotency-Key)
  const { t } = useTranslation()
  const needsAck = card?.data_leaves ?? false

  async function submit(e: FormEvent) {
    e.preventDefault()
    let created
    try {
      created = await connect.mutateAsync({
        idempotencyKey: requestKey,
        name,
        catalog_slug: card?.slug ?? null,
        url: card?.url ? null : url,
        auth: sentAuth,
        secret: sentAuth === "none" ? null : sentAuth === "basic" ? `${user.trim()}:${secret.trim()}` : secret.trim(),
        context: context.trim() || null,
        identity_mode: mode,
        oauth_client: mode === "tenant" ? null : clientBody(client),
      })
    } catch {
      return
    }
    toast.success(
      created.provision_status === "provisioning"
        ? t("Bağlantı kuruluyor; hazır olunca listede durumu güncellenir.")
        : mode === "user"
          ? t("Bağlantı oluşturuldu. Araçları okumak için listede “Hesabımı bağla”ya bas.")
          : created.status === "approved"
            ? t("Bağlandı. Şimdi asistanın kullanacağı araçları seçebilirsin.")
            : t("Başvuru alındı. Operatör onayından sonra araçları seçebilirsin.")
    )
    onDone()
  }

  return (
    <form onSubmit={(e) => void submit(e)} className="flex flex-col gap-4">
      <DialogHeader>
        <DialogTitle>{card ? t("{{name}} bağla", { name: card.name }) : t("Özel MCP sunucusu")}</DialogTitle>
        <DialogDescription>
          {mode === "user"
            ? t("Her kullanıcının belirteci model geçidinde şifreli saklanır; portal ve asistanlar görmez.")
            : t("Belirteç yalnızca model geçidinde şifreli saklanır; portal ve asistanlar görmez.")}
        </DialogDescription>
      </DialogHeader>
      <FormField id="mcp-name" label={t("Bağlantı adı")} help={t("Asistan formunda ve cevaplarda bu adla görünür.")}>
        {(aria) => (
          <Input id="mcp-name" {...aria} value={name} maxLength={60} onChange={(e) => setName(e.target.value)} />
        )}
      </FormField>
      {card?.url ? (
        <div className="flex flex-col gap-1">
          <span className="text-sm font-medium">{t("Adres")}</span>
          <code className="rounded-md bg-secondary px-2 py-1.5 font-mono text-[13px] break-all" translate="no">
            {card.url}
          </code>
        </div>
      ) : (
        <FormField
          id="mcp-address"
          label={t("MCP adresi")}
          help={t("https ile, genel internetten erişilebilir (ör. https://mcp.firma.com.tr/mcp).")}
        >
          {(aria) => (
            <Input
              id="mcp-address"
              {...aria}
              value={url}
              maxLength={300}
              className="font-mono text-[13px]"
              placeholder="https://"
              onChange={(e) => setUrl(e.target.value)}
            />
          )}
        </FormField>
      )}
      <IdentityModeField value={mode} onChange={setMode} />
      {shared && !card && (
        <FormField
          id="mcp-identity"
          label={mode === "mixed" ? t("Kurum hesabının kimlik doğrulaması") : t("Kimlik doğrulama")}
        >
          {(aria) => (
            <NativeSelect
              id="mcp-identity"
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
      {shared && auth === "basic" && (
        <FormField
          id="mcp-user"
          label={t("E-posta (kullanıcı adı)")}
          help={t("Anahtarı oluşturan hesabın e-postası; araçlar bu hesabın yetkileriyle çalışır.")}
        >
          {(aria) => (
            <Input
              id="mcp-user"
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
      {shared && auth !== "none" && (
        <FormField id="mcp-token" label={auth === "api_key" || auth === "basic" ? t("API anahtarı") : t("Belirteç")}>
          {(aria) => (
            <Input
              id="mcp-token"
              {...aria}
              type="password"
              autoComplete="off"
              value={secret}
              onChange={(e) => setSecret(e.target.value)}
            />
          )}
        </FormField>
      )}
      {mode !== "tenant" && <OAuthClientFields value={client} onChange={setClient} />}
      <ContextField card={card} value={context} onChange={setContext} />
      {needsAck && card && (
        <label className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/5 p-3 text-[13px]">
          <input
            type="checkbox"
            className="mt-0.5 size-4 accent-[var(--primary)]"
            checked={accepted}
            onChange={(e) => setAccepted(e.target.checked)}
          />
          <span>
            <Trans
              i18nKey="Bu araçları kullanan sorularda soru ve sonuçların <b>{{vendor}}</b> hizmetine gideceğini, verinin veri merkezimizden çıkacağını anladım."
              values={{ vendor: card.vendor }}
              components={{ b: <strong className="font-medium" /> }}
            />
          </span>
        </label>
      )}
      {connect.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(connect.error)}
        </p>
      )}
      <Button
        type="submit"
        disabled={
          connect.isPending ||
          name.trim().length < 3 ||
          (!card?.url && !url.trim()) ||
          (sentAuth !== "none" && !secret) ||
          (sentAuth === "basic" && !/^[^:\s]+$/.test(user.trim())) ||
          (!!card?.context_required && !context.trim()) ||
          (needsAck && !accepted)
        }
      >
        {connect.isPending ? t("Gönderiliyor…") : t("Bağlantı başvurusu yap")}
      </Button>
    </form>
  )
}
/** Bağlantı bilgisi (site adresi, varsayılan proje…): bu bağlantıyı kullanan asistanların talimatına eklenir. */
export function ContextField({
  card,
  value,
  onChange,
}: {
  card: McpCard | null
  value: string
  onChange: (v: string) => void
}) {
  const { t } = useTranslation()
  const label = card?.context_label ?? t("Bağlam (isteğe bağlı)")
  return (
    <FormField
      id="mcp-context"
      label={label}
      help={t(
        "Bu bağlantıyı kullanan her asistana verilir (ör. site adresi, varsayılan proje). Asistan talimatına ayrıca yazman gerekmez."
      )}
    >
      {(aria) => (
        <Textarea
          id="mcp-context"
          {...aria}
          rows={2}
          maxLength={1000}
          value={value}
          placeholder={card?.context_placeholder ?? undefined}
          onChange={(e) => onChange(e.target.value)}
        />
      )}
    </FormField>
  )
}
