/** SSO sihirbazı (ADR-034): sağlayıcı bağlantı formu (OIDC / SAML). */
import { useForm, useWatch } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { FormField } from "@/components/shared/form-field"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect } from "@/components/ui/native-select"
import { applyServerError } from "@/lib/form-errors"
import { SSO_PROVIDERS } from "@/lib/sso"
import { useUpdateSso } from "../../hooks/use-tenant"
import { METADATA_HINTS, ssoSchema, toSsoBody } from "../../schemas"
import type { SsoFormInput, SsoFormValues } from "../../schemas"
import type { Sso } from "../../types"
import { CopyRow } from "@/features/tenant/components/sso-wizard/steps-parts"
import { InlineError } from "@/components/shared/inline-error"

const FIELDS = ["protocol", "provider", "metadata_url", "client_id", "client_secret", "domain"] as const
export function ConnectionForm({ sso, step, onStep }: { sso: Sso; step: number; onStep: (s: number) => void }) {
  const { t } = useTranslation()
  const save = useUpdateSso()
  const c = sso.config
  const form = useForm<SsoFormInput, unknown, SsoFormValues>({
    resolver: zodResolver(ssoSchema),
    defaultValues: {
      protocol: c?.protocol ?? "oidc",
      provider: c?.provider ?? "entra",
      metadata_url: c?.metadata_url ?? "",
      client_id: c?.client_id ?? "",
      client_secret: "",
      has_secret: c?.has_secret ?? false,
      domain: c?.domain ?? "",
      email_claim: c?.email_claim ?? "",
      group_claim: c?.group_claim ?? "",
    },
    mode: "onSubmit",
    reValidateMode: "onChange",
  })
  const { errors } = form.formState
  const [protocol, provider] = useWatch({ control: form.control, name: ["protocol", "provider"] })
  const defaults = sso.claim_defaults[`${protocol}/${provider}`]
  const sp = sso.service_provider
  const onSubmit = form.handleSubmit((values) =>
    save.mutate(toSsoBody(values), {
      onSuccess: () => {
        toast.success(t("Bağlantı bilgileri kaydedildi."))
        onStep(2)
      },
      onError: (e) =>
        applyServerError(
          form,
          e,
          { sso_url_not_public: "metadata_url", sso_public_domain: "domain", sso_domain_taken: "domain" },
          FIELDS
        ),
    })
  )
  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-5">
      <div className={step === 0 ? "flex flex-col gap-5" : "hidden"}>
        <div className="grid gap-4 sm:grid-cols-2">
          <FormField id="sso-provider" label={t("Kimlik sağlayıcı")}>
            {(aria) => (
              <NativeSelect id="sso-provider" {...aria} {...form.register("provider")}>
                {Object.entries(SSO_PROVIDERS).map(([value, label]) => (
                  <option key={value} value={value}>
                    {t(label)}
                  </option>
                ))}
              </NativeSelect>
            )}
          </FormField>
          <FormField
            id="sso-protocol"
            label={t("Protokol")}
            help={t("Bilmiyorsan OIDC seç. AD FS'te iki protokol de olur; grupları SAML daha kolay taşır.")}
          >
            {(aria) => (
              <NativeSelect id="sso-protocol" {...aria} {...form.register("protocol")}>
                <option value="oidc">OpenID Connect (OIDC)</option>
                <option value="saml">SAML 2.0</option>
              </NativeSelect>
            )}
          </FormField>
        </div>
        <div className="flex flex-col gap-2 rounded-lg border bg-muted/40 p-4">
          <h3 className="text-sm font-medium">{t("Sağlayıcında bu uygulamayı tanımla")}</h3>
          <p className="text-label text-muted-foreground">
            {protocol === "oidc"
              ? t(
                  "Sağlayıcında yeni bir web uygulaması oluştur, yönlendirme adresine aşağıdakini yaz. Uygulamanın istemci kimliğini ve sırrını bir sonraki adımda gireceksin."
                )
              : t(
                  "Sağlayıcında yeni bir SAML uygulaması (güvenen taraf) oluştur; meta veri adresini ya da varlık kimliği ve ACS adresini aşağıdan al."
                )}
          </p>
          <dl className="flex flex-col gap-2 text-label">
            {protocol === "oidc" ? (
              <CopyRow label={t("Yönlendirme adresi")} value={sp.redirect_uri} />
            ) : (
              <>
                <CopyRow label={t("Meta veri adresi (bizim)")} value={sp.saml_metadata_url} />
                <CopyRow label={t("Varlık kimliği (Entity ID)")} value={sp.saml_entity_id} />
                <CopyRow label={t("ACS adresi")} value={sp.redirect_uri} />
              </>
            )}
          </dl>
          <p className="text-label text-muted-foreground">
            {t("Uygulamanın e-posta ve grup bilgisini göndermesini aç (grup taleplerini gönder).")}
          </p>
        </div>
        <div className="flex justify-end">
          <Button type="button" onClick={() => onStep(1)}>
            {t("Devam")}
          </Button>
        </div>
      </div>

      <div className={step === 1 ? "flex flex-col gap-4" : "hidden"}>
        <FormField
          id="sso-metadata"
          label={protocol === "oidc" ? t("Keşif adresi (OpenID configuration)") : t("Sağlayıcının meta veri adresi")}
          error={errors.metadata_url?.message}
          help={
            <span className="font-mono break-all" translate="no">
              {METADATA_HINTS[`${protocol}/${provider}`]}
            </span>
          }
        >
          {(aria) => (
            <Input
              id="sso-metadata"
              type="url"
              inputMode="url"
              spellCheck={false}
              autoComplete="off"
              {...aria}
              {...form.register("metadata_url")}
            />
          )}
        </FormField>
        {protocol === "oidc" && (
          <div className="grid gap-4 sm:grid-cols-2">
            <FormField id="sso-client-id" label={t("İstemci kimliği (client ID)")} error={errors.client_id?.message}>
              {(aria) => (
                <Input
                  id="sso-client-id"
                  spellCheck={false}
                  autoComplete="off"
                  {...aria}
                  {...form.register("client_id")}
                />
              )}
            </FormField>
            <FormField
              id="sso-client-secret"
              label={t("İstemci sırrı (client secret)")}
              error={errors.client_secret?.message}
              help={
                c?.has_secret
                  ? t("Kayıtlı bir sır var; değiştirmek istemiyorsan boş bırak.")
                  : t("Yalnızca onaya kadar saklanır, sonra yalnızca kimlik servisinde durur.")
              }
            >
              {(aria) => (
                <Input
                  id="sso-client-secret"
                  type="password"
                  autoComplete="new-password"
                  spellCheck={false}
                  {...aria}
                  {...form.register("client_secret")}
                />
              )}
            </FormField>
          </div>
        )}
        <FormField
          id="sso-domain"
          label={t("Kurumun e-posta alan adı")}
          error={errors.domain?.message}
          help={t(
            "Bu alandaki adresler girişte sağlayıcına yönlenir. Bir sonraki adımda DNS kaydıyla sahipliğini kanıtlayacaksın."
          )}
        >
          {(aria) => (
            <Input
              id="sso-domain"
              placeholder="firma.com.tr"
              spellCheck={false}
              autoComplete="off"
              {...aria}
              {...form.register("domain")}
            />
          )}
        </FormField>
        <details className="text-label">
          <summary className="w-fit cursor-pointer text-muted-foreground hover:text-foreground">
            {t("Gelişmiş: talep adları")}
          </summary>
          <div className="mt-3 grid gap-4 sm:grid-cols-2">
            <FormField id="sso-email-claim" label={t("E-posta talebi")} help={defaults?.email}>
              {(aria) => (
                <Input
                  id="sso-email-claim"
                  placeholder={defaults?.email}
                  spellCheck={false}
                  {...aria}
                  {...form.register("email_claim")}
                />
              )}
            </FormField>
            <FormField id="sso-group-claim" label={t("Grup talebi")} help={defaults?.group}>
              {(aria) => (
                <Input
                  id="sso-group-claim"
                  placeholder={defaults?.group}
                  spellCheck={false}
                  {...aria}
                  {...form.register("group_claim")}
                />
              )}
            </FormField>
          </div>
        </details>
        {errors.root && <InlineError>{errors.root.message}</InlineError>}
        <div className="flex justify-between gap-2">
          <Button type="button" variant="outline" onClick={() => onStep(0)}>
            {t("Geri")}
          </Button>
          <Button type="submit" disabled={save.isPending}>
            {save.isPending ? t("Kaydediliyor…") : t("Kaydet ve devam et")}
          </Button>
        </div>
      </div>
    </form>
  )
}
