import { useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { useApplications, useApprove, useReject } from "../hooks"
import { statusOf } from "../status"
import type { OpsTenant } from "../types"
import { ReasonDialog } from "./reason-dialog"

/** Bekleyen başvurular (ADR-014): taklidi yakalamak için kurum adı + kısa ad + başvuranın alan adı yan yana. */
export function ApplicationsPanel() {
  const apps = useApplications()
  const { t } = useTranslation()
  if (apps.isPending) return <LoadingSkeleton rows={3} />
  if (apps.isError) return <ErrorState error={apps.error} onRetry={() => apps.refetch()} />
  if (apps.data.length === 0)
    return (
      <EmptyState
        description={t("Bekleyen başvuru yok. Yeni başvuru gelince operatör adresine e-posta gider ve burada görünür.")}
      />
    )
  return (
    <ul className="grid gap-4 lg:grid-cols-2" aria-label={t("Bekleyen başvurular")}>
      {apps.data.map((a) => (
        <ApplicationCard key={a.tenant_id} app={a} />
      ))}
    </ul>
  )
}

function ApplicationCard({ app }: { app: OpsTenant }) {
  const { t } = useTranslation()
  const status = statusOf(app.status)
  const reject = useReject()
  return (
    <li className="flex min-w-0 flex-col gap-4 rounded-xl border bg-card p-5 shadow-xs">
      <div className="flex min-w-0 items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="truncate text-base font-semibold">{app.name}</h2>
          <p className="truncate font-mono text-[13px] text-muted-foreground" translate="no">
            {app.slug}
          </p>
        </div>
        <StatusBadge tone={status.tone}>{t(status.label)}</StatusBadge>
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
        <dt className="text-muted-foreground">{t("Başvuranın alan adı")}</dt>
        <dd className="truncate" translate="no">
          {app.requester_domain ? `@${app.requester_domain}` : "—"}
        </dd>
        <dt className="text-muted-foreground">{t("Başvuru")}</dt>
        <dd>{formatDateTime(app.created_at)}</dd>
      </dl>
      <div className="flex flex-wrap gap-2">
        <ApproveButton app={app} />
        {app.status === "pending_approval" && (
          <ReasonDialog
            trigger={
              <Button variant="outline" className="text-destructive hover:text-destructive">
                {t("Reddet")}
              </Button>
            }
            title={t("{{name}} başvurusu reddedilsin mi?", { name: app.name })}
            description={t("Başvuranın üyeliği kalkar, kısa ad serbest kalır. Başvuran yeniden başvurabilir.")}
            confirmLabel={t("Reddet")}
            pendingLabel={t("Reddediliyor…")}
            pending={reject.isPending}
            error={reject.isError ? reject.error : null}
            onReset={() => reject.reset()}
            onConfirm={(reason, close) =>
              reject.mutate(
                { slug: app.slug, reason },
                {
                  onSuccess: () => {
                    close()
                    toast.success(t("{{name}} başvurusu reddedildi.", { name: app.name }))
                  },
                }
              )
            }
          />
        )}
      </div>
    </li>
  )
}

function ApproveButton({ app }: { app: OpsTenant }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const approve = useApprove()
  const resume = app.status === "provisioning"
  return (
    <AlertDialog
      open={open}
      onOpenChange={(next) => {
        if (approve.isPending) return
        setOpen(next)
        if (!next) approve.reset()
      }}
    >
      <AlertDialogTrigger asChild>
        <Button>{resume ? t("Kurulumu tamamla") : t("Onayla")}</Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-words">
            {resume
              ? t("{{name}} kurulumu tamamlansın mı?", { name: app.name })
              : t("{{name}} onaylansın mı?", { name: app.name })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t(
              "Kimlik organizasyonu ve model takımı kurulur, kurum etkinleşir; başvurana onay e-postası gider. Kısa adı ve alan adını kontrol ettiğinden emin ol."
            )}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {approve.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(approve.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={approve.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button
            disabled={approve.isPending}
            onClick={() =>
              approve.mutate(app.slug, {
                onSuccess: () => {
                  setOpen(false)
                  toast.success(t("{{name}} etkinleştirildi.", { name: app.name }))
                },
              })
            }
          >
            {approve.isPending ? t("Kuruluyor…") : resume ? t("Kurulumu tamamla") : t("Onayla ve kur")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
