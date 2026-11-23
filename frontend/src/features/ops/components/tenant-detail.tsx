import { useState, type ReactNode } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { StatusBadge } from "@/components/shared/status-badge"
import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import { formatDateTime } from "@/lib/format"
import { grafanaTenantLogsUrl } from "../api"
import { useOpsTools, useReactivate, useSuspend, useTenant } from "../hooks"
import { statusOf } from "../status"
import type { OpsTenant, OpsTenantDetail } from "../types"
import { BillingForm } from "./billing-form"
import { ReasonDialog } from "./reason-dialog"

/** Kurum ayrıntısı: yalnızca sayılar ve kullanım (müşteri içeriği yok, ADR-029); askıya al / geri aç.
 * Gövde (sekmeler) rotadan gelir (`body`): özellikler birbirini içe aktarmaz, rota birleştirir; faturalama formu
 * bu özelliğin, gövdeye hazır verilir (etkin ya da askıdaki kurumda). */
export function TenantDetail({
  slug,
  body,
}: {
  slug: string
  body: (detail: OpsTenantDetail, billing: ReactNode) => ReactNode
}) {
  const { t } = useTranslation()
  const detail = useTenant(slug)
  if (detail.isPending)
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title={slug} />
        <LoadingSkeleton rows={4} />
      </div>
    )
  if (detail.isError)
    return (
      <div className="flex flex-col gap-6">
        <PageHeader title={slug} />
        <ErrorState error={detail.error} onRetry={() => detail.refetch()} />
      </div>
    )
  const { tenant } = detail.data
  const s = statusOf(tenant.status)
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={tenant.name}
        description={t("{{slug}} · başvuru {{date}} · @{{domain}}", {
          slug: tenant.slug,
          date: formatDateTime(tenant.created_at),
          domain: tenant.requester_domain ?? "—",
        })}
        actions={<TenantActions tenant={tenant} />}
      />
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <StatusBadge tone={s.tone}>{t(s.label)}</StatusBadge>
        <TenantLogsLink tenantId={tenant.tenant_id} />
        <span className="text-muted-foreground">
          {t("Son etkinlik: {{when}}", {
            when: tenant.last_activity ? formatDateTime(tenant.last_activity) : "—",
          })}
        </span>
      </div>
      {body(
        detail.data,
        tenant.status === "active" || tenant.status === "suspended" ? (
          <BillingForm tenant={tenant} monthSpend={detail.data.month_spend} />
        ) : null
      )}
    </div>
  )
}

function TenantActions({ tenant }: { tenant: OpsTenant }) {
  const { t } = useTranslation()
  const suspend = useSuspend()
  if (tenant.status === "suspended") return <ReactivateButton tenant={tenant} />
  if (tenant.status !== "active") return null
  return (
    <ReasonDialog
      trigger={
        <Button variant="outline" className="text-destructive hover:text-destructive">
          {t("Askıya al")}
        </Button>
      }
      title={t("{{name}} askıya alınsın mı?", { name: tenant.name })}
      description={t(
        "Kurumun tüm API anahtarları hemen engellenir, portal ve gömülü asistanlar durur. Veri silinmez; geri açılabilir."
      )}
      confirmLabel={t("Askıya al")}
      pendingLabel={t("Askıya alınıyor…")}
      pending={suspend.isPending}
      error={suspend.isError ? suspend.error : null}
      onReset={() => suspend.reset()}
      onConfirm={(reason, close) =>
        suspend.mutate(
          { slug: tenant.slug, reason },
          {
            onSuccess: (r) => {
              close()
              toast.success(
                t("{{name}} askıya alındı ({{n}} anahtar engellendi).", { name: tenant.name, n: r.keys_changed })
              )
            },
          }
        )
      }
    />
  )
}

function ReactivateButton({ tenant }: { tenant: OpsTenant }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const reactivate = useReactivate()
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={setOpen}
      title={t("{{name}} yeniden etkinleşsin mi?", { name: tenant.name })}
      description={t("API anahtarlarının engeli kalkar, portal erişimi döner.")}
      confirmLabel={t("Geri aç")}
      pendingLabel={t("Açılıyor…")}
      destructive={false}
      mutation={reactivate}
      onConfirm={(close) =>
        reactivate.mutate(tenant.slug, {
          onSuccess: () => {
            close()
            toast.success(t("{{name}} yeniden etkin.", { name: tenant.name }))
          },
        })
      }
      trigger={<Button>{t("Geri aç")}</Button>}
    />
  )
}

/** Kurumun logları Grafana'da (araç bağlantısı tanımlıysa). */
function TenantLogsLink({ tenantId }: { tenantId: string }) {
  const { t } = useTranslation()
  const grafana = useOpsTools().data?.find((x) => x.key === "grafana")
  if (!grafana) return null
  return (
    <a
      href={grafanaTenantLogsUrl(grafana.url, tenantId)}
      target="_blank"
      rel="noopener noreferrer"
      className="text-primary underline-offset-4 hover:underline"
    >
      {t("Loglar (Grafana, 24 saat)")}
    </a>
  )
}
