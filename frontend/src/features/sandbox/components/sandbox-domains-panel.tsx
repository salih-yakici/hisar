import { useId, useState } from "react"
import { GlobeLockIcon, PlusIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import type { SandboxDomain } from "../api"
import { useAddSandboxDomain, useDeleteSandboxDomain, useSandboxDomains } from "../hooks"
import { BulkDomainsDialog } from "./bulk-domains-dialog"

/**
 * Sandbox ağ izin listesi (ADR-053): kod çalıştırma ve web tarayıcısı (TA) yalnızca buradaki alanlara HTTPS ile çıkar. Liste boşsa ağ
 * kapalıdır; asistanda "İnternete çıkabilir" ayrıca açık olmalı. Ad vekilde çözülür, iç adreslere hiç gidilmez.
 */
export function SandboxDomainsPanel() {
  const { t } = useTranslation()
  const domains = useSandboxDomains()
  return (
    <section
      id="internet-erisimi"
      aria-labelledby="sandbox-ag-baslik"
      className="flex flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs"
    >
      <div className="flex items-start gap-4">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <GlobeLockIcon aria-hidden className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
          <h2 id="sandbox-ag-baslik" className="text-base font-semibold">
            {t("İnternet erişimi")}
          </h2>
          <p className="text-sm text-muted-foreground">
            {t(
              'Kod çalıştırma ve web tarayıcısı varsayılan olarak ağsızdır. İkisi de yalnızca buradaki alan adlarına HTTPS ile çıkar; başka adres, düz HTTP ve iç ağ kapalıdır. Asistanda "İnternete çıkabilir" ya da "Web tarayıcısı" ayrıca açık olmalı. Değişiklik bir sonraki çalıştırmadan geçerlidir.'
            )}
          </p>
        </div>
      </div>
      {domains.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : domains.isError ? (
        <ErrorState error={domains.error} onRetry={() => void domains.refetch()} />
      ) : (
        <>
          {domains.data.length > 0 ? (
            <ul className="flex flex-col divide-y rounded-lg border" aria-label={t("İzinli alan adları")}>
              {domains.data.map((d) => (
                <DomainRow key={d.id} domain={d} />
              ))}
            </ul>
          ) : (
            <p className="rounded-lg border border-dashed p-3 text-sm text-muted-foreground">
              {t("Liste boş: kod çalıştırma ve web tarayıcısı hiçbir yere bağlanamaz.")}
            </p>
          )}
          <AddDomain />
        </>
      )}
    </section>
  )
}

function AddDomain() {
  const { t } = useTranslation()
  const add = useAddSandboxDomain()
  const [domain, setDomain] = useState("")
  const [note, setNote] = useState("")
  const domainId = useId()
  const noteId = useId()

  async function onSubmit() {
    try {
      const created = await add.mutateAsync({ domain: domain.trim(), note: note.trim() || undefined })
      setDomain("")
      setNote("")
      toast.success(t("{{domain}} eklendi.", { domain: created.domain }))
    } catch {
      // hata aşağıda
    }
  }

  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={(e) => {
        e.preventDefault()
        void onSubmit()
      }}
    >
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={domainId}>{t("Alan adı")}</Label>
          <Input
            id={domainId}
            inputMode="url"
            autoComplete="off"
            spellCheck={false}
            placeholder="api.firma.com.tr"
            aria-describedby={`${domainId}-ipucu`}
            value={domain}
            maxLength={260}
            onChange={(e) => setDomain(e.target.value)}
          />
          <p id={`${domainId}-ipucu`} className="text-xs text-muted-foreground">
            {t(
              "Joker: *.firma.com.tr, firma.com.tr'nin bütün alt alanlarını kapsar (ör. api.firma.com.tr, www.firma.com.tr); firma.com.tr'nin kendisini ayrıca ekle."
            )}
          </p>
        </div>
        <div className="flex flex-col gap-1.5">
          <Label htmlFor={noteId}>{t("Not (isteğe bağlı)")}</Label>
          <Input
            id={noteId}
            placeholder={t("ör. kur bilgisi servisi")}
            value={note}
            maxLength={200}
            onChange={(e) => setNote(e.target.value)}
          />
        </div>
      </div>
      {add.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(add.error)}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={!domain.trim() || add.isPending}>
          <PlusIcon aria-hidden /> {add.isPending ? t("Ekleniyor…") : t("Alan adı ekle")}
        </Button>
        <BulkDomainsDialog />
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
        <span className="min-w-0 flex-1 truncate font-mono text-[13px]" translate="no" title={d.domain}>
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
      {remove.isError && (
        <p role="alert" className="text-xs text-destructive">
          {errorMessage(remove.error)}
        </p>
      )}
    </li>
  )
}
