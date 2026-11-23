import { useId, useState } from "react"
import { zodResolver } from "@hookform/resolvers/zod"
import { GlobeLockIcon, PlusIcon, Trash2Icon } from "lucide-react"
import { useForm, useWatch } from "react-hook-form"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { FormField } from "@/components/shared/form-field"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { formatDateTime } from "@/lib/format"
import { applyServerError } from "@/lib/form-errors"
import type { DomainKind, SandboxDomain } from "../api"
import { useAddSandboxDomain, useDeleteSandboxDomain, useSandboxDomains, useSandboxInternet } from "../hooks"
import { domainSchema, type DomainFormValues } from "../schemas"
import { BulkDomainsDialog } from "./bulk-domains-dialog"
import { InternetModeChooser } from "@/features/sandbox/components/internet-mode-chooser"
import { InlineError } from "@/components/shared/inline-error"

/**
 * İnternet erişimi (ADR-053, IE): kod çalıştırma ve web tarayıcısı (TA) aynı kuralla çıkar. İzin listesi kipinde
 * yalnızca listedeki alanlara (liste boşsa ağ kapalı); açık kipte engel listesi dışında her genel siteye. Ad vekilde
 * çözülür, iç adreslere hiç gidilmez. Kip değişince öteki listenin satırları saklanır.
 */
export function SandboxDomainsPanel() {
  const { t } = useTranslation()
  const domains = useSandboxDomains()
  const internet = useSandboxInternet()
  return (
    <section
      id="internet-access"
      aria-labelledby="sandbox-network-title"
      className="flex scroll-mt-20 flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs"
    >
      <div className="flex items-start gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <GlobeLockIcon aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id="sandbox-network-title" className="text-base font-semibold">
            {t("İnternet erişimi")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t(
              'Kod çalıştırma ve web tarayıcısı internete yalnızca HTTPS ile ve aşağıdaki kurala göre çıkar; düz HTTP, iç ağ ve özel adresler her durumda kapalıdır. Asistanda "İnternete çıkabilir" ya da "Web tarayıcısı" ayrıca açık olmalı. Değişiklik bir sonraki çalıştırmadan geçerlidir.'
            )}
          </p>
        </div>
      </div>
      {domains.isPending || internet.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : domains.isError || internet.isError ? (
        <ErrorState
          error={domains.error ?? internet.error}
          onRetry={() => void Promise.all([domains.refetch(), internet.refetch()])}
        />
      ) : (
        <DomainLists
          mode={internet.data.mode}
          kind={internet.data.mode === "open" ? "block" : "allow"}
          domains={domains.data}
        />
      )}
    </section>
  )
}

function DomainLists({
  mode,
  kind,
  domains,
}: {
  mode: "allowlist" | "open"
  kind: DomainKind
  domains: SandboxDomain[]
}) {
  const { t } = useTranslation()
  const shown = domains.filter((d) => d.kind === kind)
  const kept = domains.length - shown.length
  return (
    <>
      <InternetModeChooser mode={mode} />
      <h3 className="text-sm font-medium">
        {kind === "allow" ? t("İzinli alan adları") : t("Engellenen alan adları")}
      </h3>
      {shown.length > 0 ? (
        <ul
          className="flex flex-col divide-y rounded-lg border"
          aria-label={kind === "allow" ? t("İzinli alan adları") : t("Engellenen alan adları")}
        >
          {shown.map((d) => (
            <DomainRow key={d.id} domain={d} />
          ))}
        </ul>
      ) : (
        <p className="rounded-lg border border-dashed p-3 text-sm text-muted-foreground">
          {kind === "allow"
            ? t("Liste boş: kod çalıştırma ve web tarayıcısı hiçbir yere bağlanamaz.")
            : t("Engel yok: kod çalıştırma ve web tarayıcısı her genel siteye HTTPS ile çıkabilir.")}
        </p>
      )}
      {kept > 0 && (
        <p className="text-xs text-muted-foreground">
          {kind === "allow"
            ? t("Engel listesinde {{count}} alan adı saklanıyor; Bütün internet kipinde geçerli.", { count: kept })
            : t("İzin listesinde {{count}} alan adı saklanıyor; İzin listesi kipine dönünce geçerli.", {
                count: kept,
              })}
        </p>
      )}
      <AddDomain kind={kind} />
    </>
  )
}

function AddDomain({ kind }: { kind: DomainKind }) {
  const { t } = useTranslation()
  const add = useAddSandboxDomain()
  const form = useForm<DomainFormValues>({
    resolver: zodResolver(domainSchema),
    defaultValues: { domain: "", note: "" },
  })
  const values = useWatch({ control: form.control }) as DomainFormValues
  const { errors } = form.formState
  const domainId = useId()
  const noteId = useId()

  const onSubmit = form.handleSubmit((v) =>
    add.mutate(
      { domain: v.domain, note: v.note || undefined, kind },
      {
        onSuccess: (created) => {
          form.reset({ domain: "", note: "" })
          toast.success(t("{{domain}} eklendi.", { domain: created.domain }))
        },
        onError: (error) =>
          applyServerError(form, error, { sandbox_domain_invalid: "domain", sandbox_domain_exists: "domain" }, [
            "domain",
            "note",
          ]),
      }
    )
  )

  return (
    <form className="flex flex-col gap-3" onSubmit={(e) => void onSubmit(e)}>
      <div className="grid gap-3 sm:grid-cols-2">
        <FormField
          id={domainId}
          label={t("Alan adı")}
          error={errors.domain?.message}
          help={t(
            "Joker: *.firma.com.tr, firma.com.tr'nin bütün alt alanlarını kapsar (ör. api.firma.com.tr, www.firma.com.tr); firma.com.tr'nin kendisini ayrıca ekle."
          )}
        >
          {(aria) => (
            <Input
              id={domainId}
              inputMode="url"
              autoComplete="off"
              spellCheck={false}
              placeholder="api.firma.com.tr"
              maxLength={260}
              {...aria}
              {...form.register("domain")}
            />
          )}
        </FormField>
        <FormField id={noteId} label={t("Not (isteğe bağlı)")} error={errors.note?.message}>
          {(aria) => (
            <Input
              id={noteId}
              placeholder={t("ör. kur bilgisi servisi")}
              maxLength={200}
              {...aria}
              {...form.register("note")}
            />
          )}
        </FormField>
      </div>
      {errors.root && <InlineError>{errors.root.message}</InlineError>}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={!domainSchema.safeParse(values).success || add.isPending}>
          <PlusIcon aria-hidden /> {add.isPending ? t("Ekleniyor…") : t("Alan adı ekle")}
        </Button>
        <BulkDomainsDialog kind={kind} />
      </div>
    </form>
  )
}

function DomainRow({ domain: d }: { domain: SandboxDomain }) {
  const { t } = useTranslation()
  const remove = useDeleteSandboxDomain()
  const [confirming, setConfirming] = useState(false)
  return (
    <li className="flex flex-col gap-1 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="min-w-0 flex-1 truncate font-mono text-label" translate="no" title={d.domain}>
          {d.domain}
        </span>
        {confirming ? (
          <span className="flex items-center gap-2 text-sm">
            {t("Kaldırılsın mı?")}
            <Button
              type="button"
              variant="destructive"
              size="sm"
              disabled={remove.isPending}
              onClick={() =>
                remove.mutate(d.id, {
                  onSuccess: () => toast.success(t("{{domain}} kaldırıldı.", { domain: d.domain })),
                })
              }
            >
              {t("Kaldır")}
            </Button>
            <Button type="button" variant="ghost" size="sm" onClick={() => setConfirming(false)}>
              {t("Vazgeç")}
            </Button>
          </span>
        ) : (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            aria-label={t("{{domain}} alan adını kaldır", { domain: d.domain })}
            onClick={() => setConfirming(true)}
          >
            <Trash2Icon aria-hidden />
          </Button>
        )}
      </div>
      <p className="text-xs break-words text-muted-foreground">
        {[d.note, d.created_at && formatDateTime(d.created_at)].filter(Boolean).join(" · ")}
      </p>
      {remove.isError && <InlineError error={remove.error} className="text-xs" />}
    </li>
  )
}
