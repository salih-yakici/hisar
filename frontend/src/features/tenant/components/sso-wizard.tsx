import { useState } from "react"
import { useForm, useWatch } from "react-hook-form"
import { zodResolver } from "@hookform/resolvers/zod"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { CopyButton } from "@/components/shared/copy-button"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { FormField } from "@/components/shared/form-field"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Stepper } from "@/components/shared/stepper"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { NativeSelect } from "@/components/ui/native-select"
import { errorMessage } from "@/lib/errors"
import { applyServerError } from "@/lib/form-errors"
import { formatDateTime } from "@/lib/format"
import { k } from "@/lib/i18n"
import { SSO_PROVIDERS, ssoStatus } from "@/lib/sso"
import {
  useSaveSso,
  useSetSsoEnabled,
  useSso,
  useSubmitSso,
  useVerifySsoDomain,
  useWithdrawSso,
} from "../hooks/use-tenant"
import { METADATA_HINTS, ssoSchema, toSsoBody, type SsoFormInput, type SsoFormValues } from "../sso-schema"
import type { Sso } from "../types"
import { SsoGroupMap } from "./sso-group-map"

const STEPS = [
  { id: "saglayici", label: k("Sağlayıcı") },
  { id: "baglanti", label: k("Bağlantı") },
  { id: "alan", label: k("Alan adı") },
  { id: "gonder", label: k("Onaya gönder") },
]

/** Tamamlanan en ileri adım: kayıt yoksa hiçbiri, kayıt varsa alan adı adımı, alan doğrulanmışsa gönderme. */
function reachedOf(sso: Sso): number {
  if (!sso.config) return 0
  return sso.config.domain_verified ? 3 : 2
}

/**
 * Kurumsal giriş (ADR-034): kurum sahibi kendi kimlik sağlayıcısını (Entra ID, AD FS, Google, Okta) bağlar.
 * Sihirbaz → DNS ile alan kanıtı → operatör onayı. Yönetici görür ve grup eşler; üye bu ekrana gelmez.
 */
export function SsoWizard({ isOwner }: { isOwner: boolean }) {
  const { t } = useTranslation()
  const sso = useSso()
  const [editing, setEditing] = useState(false)
  if (sso.isPending) return <LoadingSkeleton rows={6} />
  if (sso.isError) return <ErrorState error={sso.error} onRetry={() => void sso.refetch()} />
  const data = sso.data
  const status = ssoStatus(data.status)
  const live = ["live", "live_pending", "live_draft", "disabled"].includes(data.status)
  const showWizard = isOwner && (!live || editing) && data.status !== "submitted" && data.status !== "live_pending"
  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 flex-col gap-1">
            <div className="flex items-center gap-2">
              <h2 className="text-base font-semibold">{t("Durum")}</h2>
              <StatusBadge tone={status.tone}>{t(status.label)}</StatusBadge>
            </div>
            <p className="text-[13px] text-muted-foreground">
              {t(
                "Çalışanların kurumunun hesabıyla giriş yapar; ilk girişte kuruma üye olarak eklenir. Zorunlu değil — davet ve parolayla giriş sürer."
              )}
            </p>
          </div>
          {isOwner && live && !editing && data.status !== "live_pending" && (
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={() => setEditing(true)}>
                {t("Bağlantıyı değiştir")}
              </Button>
              <EnableToggle enabled={data.status !== "disabled"} />
            </div>
          )}
        </div>
        {data.config?.review_note && ["rejected", "draft", "live_draft"].includes(data.status) && (
          <p role="status" className="rounded-md border border-destructive/30 bg-destructive/5 p-3 text-[13px]">
            {t("Operatör notu: {{note}}", { note: data.config.review_note })}
          </p>
        )}
        {(data.status === "submitted" || data.status === "live_pending") && data.config?.submitted_at && (
          <p className="text-[13px] text-muted-foreground">
            {t("{{who}} {{when}} tarihinde onaya gönderdi. Operatör inceleyince bu sayfada sonucu görürsün.", {
              who: data.config.submitted_by ?? "—",
              when: formatDateTime(data.config.submitted_at),
            })}
          </p>
        )}
        {data.config && !showWizard && <ConfigSummary sso={data} />}
      </section>
      {!isOwner && !data.config && (
        <EmptyState description={t("Kurumsal girişi kurum sahibi kurar. Kurmak için kurum sahibine başvur.")} />
      )}
      {showWizard && <Wizard sso={data} onDone={() => setEditing(false)} />}
      {data.config && <SsoGroupMap sso={data} />}
    </div>
  )
}

function Wizard({ sso, onDone }: { sso: Sso; onDone: () => void }) {
  const { t } = useTranslation()
  const reached = reachedOf(sso)
  const [step, setStep] = useState(sso.config ? reached : 0)
  return (
    <section aria-labelledby="sso-sihirbaz" className="flex flex-col gap-5 rounded-xl border bg-card p-5 shadow-xs">
      <h2 id="sso-sihirbaz" className="sr-only">
        {t("Kurulum")}
      </h2>
      <Stepper
        steps={STEPS.map((s) => ({ ...s, label: t(s.label) }))}
        current={step}
        // Gönderme adımı yalnızca "Devam" ile açılır: Stepper ulaşılabilir adımı tamamlanmış gösterir
        reached={Math.max(Math.min(reached, 2), step)}
        onSelect={setStep}
      />
      {step <= 1 ? (
        <ConnectionForm sso={sso} step={step} onStep={setStep} />
      ) : step === 2 ? (
        <DomainStep sso={sso} onNext={() => setStep(3)} />
      ) : (
        <SubmitStep sso={sso} onDone={onDone} />
      )}
    </section>
  )
}

const FIELDS = ["protocol", "provider", "metadata_url", "client_id", "client_secret", "domain"] as const

function ConnectionForm({ sso, step, onStep }: { sso: Sso; step: number; onStep: (s: number) => void }) {
  const { t } = useTranslation()
  const save = useSaveSso()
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
          <p className="text-[13px] text-muted-foreground">
            {protocol === "oidc"
              ? t(
                  "Sağlayıcında yeni bir web uygulaması oluştur, yönlendirme adresine aşağıdakini yaz. Uygulamanın istemci kimliğini ve sırrını bir sonraki adımda gireceksin."
                )
              : t(
                  "Sağlayıcında yeni bir SAML uygulaması (güvenen taraf) oluştur; meta veri adresini ya da varlık kimliği ve ACS adresini aşağıdan al."
                )}
          </p>
          <dl className="flex flex-col gap-2 text-[13px]">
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
          <p className="text-[13px] text-muted-foreground">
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
        <details className="text-[13px]">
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
        {errors.root && (
          <p role="alert" className="text-sm text-destructive">
            {errors.root.message}
          </p>
        )}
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

function CopyRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:gap-3">
      <dt className="shrink-0 text-muted-foreground sm:w-48">{label}</dt>
      <dd className="flex min-w-0 items-center gap-2">
        <code className="min-w-0 rounded bg-background px-2 py-1 break-all" translate="no">
          {value}
        </code>
        <CopyButton value={value} label={label} />
      </dd>
    </div>
  )
}

function DomainStep({ sso, onNext }: { sso: Sso; onNext: () => void }) {
  const { t } = useTranslation()
  const verify = useVerifySsoDomain()
  const verified = sso.config?.domain_verified ?? false
  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm">
        {t(
          "{{domain}} alan adının DNS'ine şu TXT kaydını ekle. Kayıt yalnızca sahipliği kanıtlar; sonra silebilirsin.",
          {
            domain: sso.config?.domain ?? "",
          }
        )}
      </p>
      <dl className="flex flex-col gap-2 rounded-lg border bg-muted/40 p-4 text-[13px]">
        <CopyRow label={t("Ad (host)")} value={sso.dns_name ?? ""} />
        <CopyRow label={t("Tür")} value="TXT" />
        <CopyRow label={t("Değer")} value={sso.dns_value ?? ""} />
      </dl>
      {verify.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(verify.error)}
        </p>
      )}
      <div className="flex flex-wrap items-center justify-end gap-2">
        {verified ? (
          <>
            <StatusBadge tone="success">{t("Alan adı doğrulandı")}</StatusBadge>
            <Button onClick={onNext}>{t("Devam")}</Button>
          </>
        ) : (
          <Button
            disabled={verify.isPending}
            onClick={() => verify.mutate(undefined, { onSuccess: () => toast.success(t("Alan adı doğrulandı.")) })}
          >
            {verify.isPending ? t("Denetleniyor…") : t("Kaydı denetle")}
          </Button>
        )}
      </div>
    </div>
  )
}

function SubmitStep({ sso, onDone }: { sso: Sso; onDone: () => void }) {
  const { t } = useTranslation()
  const submit = useSubmitSso()
  const withdraw = useWithdrawSso()
  return (
    <div className="flex flex-col gap-4">
      <ConfigSummary sso={sso} />
      <p className="text-[13px] text-muted-foreground">
        {t(
          "Gönderince platform operatörü bağlantıyı inceler ve kimlik servisine uygular; genellikle bir iş günü içinde. Onaydan sonra bu sayfadan kapatıp açabilirsin."
        )}
      </p>
      {submit.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(submit.error)}
        </p>
      )}
      <div className="flex flex-wrap justify-between gap-2">
        {sso.status === "draft" || sso.status === "rejected" ? (
          <AlertDialog>
            <AlertDialogTrigger asChild>
              <Button variant="ghost" className="text-destructive hover:text-destructive">
                {t("Kurulumu sil")}
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>{t("SSO kurulumu silinsin mi?")}</AlertDialogTitle>
                <AlertDialogDescription>
                  {t("Girdiğin bağlantı bilgileri ve alan doğrulaması silinir. Baştan kurabilirsin.")}
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>{t("Vazgeç")}</AlertDialogCancel>
                <AlertDialogAction
                  onClick={() => withdraw.mutate(undefined, { onSuccess: () => toast.success(t("Kurulum silindi.")) })}
                >
                  {t("Sil")}
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        ) : (
          <span />
        )}
        <Button
          disabled={submit.isPending}
          onClick={() =>
            submit.mutate(undefined, {
              onSuccess: () => {
                toast.success(t("Onaya gönderildi."))
                onDone()
              },
            })
          }
        >
          {submit.isPending ? t("Gönderiliyor…") : t("Onaya gönder")}
        </Button>
      </div>
    </div>
  )
}

function ConfigSummary({ sso }: { sso: Sso }) {
  const { t } = useTranslation()
  const c = sso.config
  if (!c) return null
  return (
    <dl className="grid gap-x-6 gap-y-2 rounded-md bg-muted/50 p-3 text-[13px] sm:grid-cols-[max-content_1fr]">
      <dt className="text-muted-foreground">{t("Sağlayıcı")}</dt>
      <dd>
        {t(SSO_PROVIDERS[c.provider])} · {c.protocol.toUpperCase()}
      </dd>
      <dt className="text-muted-foreground">{t("Meta veri adresi")}</dt>
      <dd className="font-mono break-all" translate="no">
        {c.metadata_url}
      </dd>
      <dt className="text-muted-foreground">{t("Alan adı")}</dt>
      <dd>
        <span className="font-mono" translate="no">
          {c.domain}
        </span>{" "}
        <StatusBadge tone={c.domain_verified ? "success" : "warning"}>
          {c.domain_verified ? t("Doğrulandı") : t("Doğrulanmadı")}
        </StatusBadge>
      </dd>
      {c.client_id && (
        <>
          <dt className="text-muted-foreground">{t("İstemci kimliği")}</dt>
          <dd className="font-mono break-all" translate="no">
            {c.client_id}
          </dd>
        </>
      )}
    </dl>
  )
}

function EnableToggle({ enabled }: { enabled: boolean }) {
  const { t } = useTranslation()
  const set = useSetSsoEnabled()
  const toggle = () =>
    set.mutate(!enabled, {
      onSuccess: () => toast.success(enabled ? t("Kurumsal giriş kapatıldı.") : t("Kurumsal giriş açıldı.")),
      onError: (e) => toast.error(errorMessage(e)),
    })
  if (!enabled)
    return (
      <Button size="sm" disabled={set.isPending} onClick={toggle}>
        {t("Aç")}
      </Button>
    )
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <Button variant="outline" size="sm" disabled={set.isPending}>
          {t("Kapat")}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{t("Kurumsal giriş kapatılsın mı?")}</AlertDialogTitle>
          <AlertDialogDescription>
            {t(
              "Sağlayıcınızla gelen girişler kuruma bağlanmaz; SSO ile eklenen kişiler parola belirleyene kadar giremez. İstediğin zaman yeniden açabilirsin."
            )}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>{t("Vazgeç")}</AlertDialogCancel>
          <AlertDialogAction onClick={toggle}>{t("Kapat")}</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
