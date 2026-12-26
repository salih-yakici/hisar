/** MCP bağlantı formu (katalogdan ya da özel adres) ve bağlam alanı. */
import { zodResolver } from "@hookform/resolvers/zod"
import { Controller, useForm, useWatch } from "react-hook-form"
import { Trans, useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { Textarea } from "@/components/ui/textarea"
import { useIdempotencyKey } from "@/hooks/use-idempotency-key"
import { applyServerError } from "@/lib/form-errors"
import { type ReportDirty, useReportDirty } from "../../hooks/use-discard-guard"
import { useConnect } from "../../hooks/use-mcp"
import { mcpConnectSchemaFor, secretOf, type McpConnectForm } from "../../schemas"
import type { McpCard } from "../../types"
import { EMPTY_CLIENT, IdentityModeField, OAuthClientFields, clientBody } from "./identity-fields"
import { InlineError } from "@/components/shared/inline-error"

export function ConnectForm({
  target,
  onDone,
  onDirty,
}: {
  target: McpCard | "ozel"
  onDone: () => void
  onDirty?: ReportDirty
}) {
  const card = target === "ozel" ? null : target
  const schema = mcpConnectSchemaFor(card)
  const form = useForm<McpConnectForm>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: card?.name ?? "",
      url: card?.url ?? "",
      mode: "tenant",
      auth: card && card.auth !== "oauth" ? card.auth : "bearer",
      user: "", // basic: kullanıcı adı (Atlassian'da e-posta)
      secret: "",
      context: "",
      accepted: false,
      client: EMPTY_CLIENT,
    },
  })
  const values = useWatch({ control: form.control, compute: (v) => v })
  const { errors, isDirty } = form.formState
  useReportDirty(isDirty, onDirty)
  const { mode, auth } = values
  const shared = mode !== "user" // kurum kimliği var mı (kurum / karma kip)
  const connect = useConnect()
  const idempotency = useIdempotencyKey()
  const { t } = useTranslation()
  const needsAck = card?.data_leaves ?? false
  const customUrl = !card?.url

  const submit = form.handleSubmit(async (v) => {
    const sentAuth = v.mode !== "user" ? v.auth : "none"
    let created
    try {
      created = await connect.mutateAsync({
        idempotencyKey: idempotency.key,
        name: v.name,
        catalog_slug: card?.slug ?? null,
        url: customUrl ? v.url : null,
        auth: sentAuth,
        secret: secretOf(sentAuth, v.user, v.secret),
        context: v.context || null,
        identity_mode: v.mode,
        oauth_client: v.mode === "tenant" ? null : clientBody(v.client),
      })
    } catch (error) {
      idempotency.afterError(error)
      // Adres hatası yalnızca adres alanı görünürken alana düşer (katalog adresi formda yok)
      const url = customUrl ? "url" : undefined
      applyServerError(
        form,
        error,
        {
          mcp_connection_exists: "name",
          mcp_url_not_public: url,
          mcp_url_unresolvable: url,
          url_not_public: url,
          url_unresolvable: url,
        },
        customUrl ? ["name", "url", "secret", "context"] : ["name", "secret", "context"]
      )
      return
    }
    toast.success(
      created.provision_status === "provisioning"
        ? t("Bağlantı kuruluyor; hazır olunca listede durumu güncellenir.")
        : v.mode === "user"
          ? t("Bağlantı oluşturuldu. İşlemlerini okumak için listeden aç ve “Hesabımı bağla”ya bas.")
          : created.status === "approved"
            ? t("Bağlandı. Şimdi asistanın kullanacağı araçları seçebilirsin.")
            : t("Başvuru alındı. Operatör onayından sonra araçları seçebilirsin.")
    )
    onDone()
  })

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
      <FormField
        id="mcp-name"
        label={t("Bağlantı adı")}
        error={errors.name?.message}
        help={t("Asistan formunda ve cevaplarda bu adla görünür.")}
      >
        {(aria) => <Input id="mcp-name" {...aria} maxLength={60} {...form.register("name")} />}
      </FormField>
      {card?.url ? (
        <div className="flex flex-col gap-1">
          <span className="text-sm font-medium">{t("Adres")}</span>
          <code className="rounded-md bg-secondary px-2 py-1.5 font-mono text-label break-all" translate="no">
            {card.url}
          </code>
        </div>
      ) : (
        <FormField
          id="mcp-address"
          label={t("MCP adresi")}
          error={errors.url?.message}
          help={t("https ile, genel internetten erişilebilir (ör. https://mcp.firma.com.tr/mcp).")}
        >
          {(aria) => (
            <Input
              id="mcp-address"
              {...aria}
              maxLength={300}
              className="font-mono md:text-label"
              placeholder="https://"
              {...form.register("url")}
            />
          )}
        </FormField>
      )}
      <Controller
        control={form.control}
        name="mode"
        render={({ field }) => <IdentityModeField value={field.value} onChange={field.onChange} />}
      />
      {shared && !card && (
        <FormField
          id="mcp-identity"
          label={mode === "mixed" ? t("Kurum hesabının kimlik doğrulaması") : t("Kimlik doğrulama")}
        >
          {(aria) => (
            <NativeSelect id="mcp-identity" {...aria} {...form.register("auth")}>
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
          error={errors.user?.message}
          help={t("Anahtarı oluşturan hesabın e-postası; araçlar bu hesabın yetkileriyle çalışır.")}
        >
          {(aria) => (
            <Input
              id="mcp-user"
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
      {shared && auth !== "none" && (
        <FormField
          id="mcp-token"
          label={auth === "api_key" || auth === "basic" ? t("API anahtarı") : t("Belirteç")}
          error={errors.secret?.message}
        >
          {(aria) => <Input id="mcp-token" {...aria} type="password" autoComplete="off" {...form.register("secret")} />}
        </FormField>
      )}
      {mode !== "tenant" && (
        <Controller
          control={form.control}
          name="client"
          render={({ field }) => <OAuthClientFields value={field.value} onChange={field.onChange} />}
        />
      )}
      <Controller
        control={form.control}
        name="context"
        render={({ field }) => (
          <ContextField card={card} value={field.value} onChange={field.onChange} error={errors.context?.message} />
        )}
      />
      {needsAck && card && (
        <label className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/5 p-3 text-label">
          <input type="checkbox" className="mt-0.5 size-4 accent-[var(--primary)]" {...form.register("accepted")} />
          <span>
            <Trans
              i18nKey="Bu araçları kullanan sorularda soru ve sonuçların <b>{{vendor}}</b> hizmetine gideceğini, verinin veri merkezimizden çıkacağını anladım."
              values={{ vendor: card.vendor }}
              components={{ b: <strong className="font-medium" /> }}
            />
          </span>
        </label>
      )}
      {errors.root && <InlineError>{errors.root.message}</InlineError>}
      <Button type="submit" disabled={connect.isPending || !schema.safeParse(values).success}>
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
  error,
}: {
  card: McpCard | null
  value: string
  onChange: (v: string) => void
  error?: string
}) {
  const { t } = useTranslation()
  const label = card?.context_label ?? t("Bağlam (isteğe bağlı)")
  return (
    <FormField
      id="mcp-context"
      label={label}
      error={error}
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
