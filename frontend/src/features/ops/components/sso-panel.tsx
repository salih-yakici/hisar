import { useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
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
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { SSO_PROVIDERS, ssoStatus, type SsoProvider } from "@/lib/sso"
import { useApproveSso, useRejectSso, useRemoveSso, useSsoQueue, useTenantSso } from "../hooks"
import type { OpsSsoRow } from "../types"
import { ReasonDialog } from "./reason-dialog"

/**
 * Kurum SSO onayı (ADR-034): meta veri adresinin kuruma ait olduğunu, alan adının DNS ile kanıtlandığını gör;
 * onay Keycloak'ta kimlik sağlayıcıyı kurar ve kurumun alanındaki e-postaları ona yönlendirir.
 */
export function SsoPanel() {
  const { t } = useTranslation()
  const queue = useSsoQueue()
  if (queue.isPending) return <LoadingSkeleton rows={3} />
  if (queue.isError) return <ErrorState error={queue.error} onRetry={() => void queue.refetch()} />
  if (queue.data.length === 0)
    return (
      <EmptyState
        description={t("Bekleyen ya da etkin SSO bağlantısı yok. Kurum sahibi sihirbazı gönderince burada görünür.")}
      />
    )
  return (
    <ul className="flex flex-col gap-3" aria-label={t("Kurum SSO bağlantıları")}>
      {queue.data.map((row) => (
        <SsoRow key={row.tenant_slug} row={row} />
      ))}
    </ul>
  )
}

/** Backend status_label ile aynı özet (kuyruk satırı ham alanları taşır). */
function rowStatus(row: OpsSsoRow): string {
  if (!row.live) return row.status
  if (!row.enabled) return "disabled"
  if (row.status === "submitted") return "live_pending"
  return row.status === "approved" ? "live" : "live_draft"
}

function SsoRow({ row }: { row: OpsSsoRow }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(row.status === "submitted")
  const detail = useTenantSso(row.tenant_slug, open)
  const approve = useApproveSso()
  const reject = useRejectSso()
  const remove = useRemoveSso()
  const status = ssoStatus(rowStatus(row))
  const cfg = detail.data?.config
  const error = approve.error ?? null
  return (
    <li className="flex min-w-0 flex-col gap-3 rounded-lg border bg-card p-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
        <div className="flex min-w-0 flex-col gap-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium">{row.tenant_name}</span>
            <StatusBadge tone={status.tone}>{t(status.label)}</StatusBadge>
            <StatusBadge tone="neutral">
              {t(SSO_PROVIDERS[row.provider as SsoProvider] ?? row.provider)} · {row.protocol.toUpperCase()}
            </StatusBadge>
          </div>
          <span className="font-mono text-xs text-muted-foreground" translate="no">
            {row.domain}
          </span>
          {row.submitted_at && (
            <span className="text-xs text-muted-foreground">
              {t("{{who}} gönderdi · {{when}}", {
                who: row.submitted_by ?? "—",
                when: formatDateTime(row.submitted_at),
              })}
            </span>
          )}
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          <Button variant="ghost" size="sm" aria-expanded={open} onClick={() => setOpen((v) => !v)}>
            {open ? t("Ayrıntıyı gizle") : t("Ayrıntı")}
          </Button>
          {row.status === "submitted" && (
            <>
              <AlertDialog>
                <AlertDialogTrigger asChild>
                  <Button size="sm" disabled={approve.isPending}>
                    {t("Onayla ve uygula")}
                  </Button>
                </AlertDialogTrigger>
                <AlertDialogContent>
                  <AlertDialogHeader>
                    <AlertDialogTitle>
                      {t("{{name}} için SSO uygulansın mı?", { name: row.tenant_name })}
                    </AlertDialogTitle>
                    <AlertDialogDescription>
                      {t(
                        "Keycloak'ta kimlik sağlayıcı kurulur; @{{domain}} adresleri girişte kurumun sağlayıcısına yönlenir ve ilk girişte kuruma üye olarak eklenir. İstemci sırrı uygulandıktan sonra veritabanından silinir.",
                        { domain: row.domain }
                      )}
                    </AlertDialogDescription>
                  </AlertDialogHeader>
                  <AlertDialogFooter>
                    <AlertDialogCancel>{t("Vazgeç")}</AlertDialogCancel>
                    <AlertDialogAction
                      onClick={() =>
                        approve.mutate(
                          { slug: row.tenant_slug },
                          { onSuccess: () => toast.success(t("{{name}} SSO'su etkin.", { name: row.tenant_name })) }
                        )
                      }
                    >
                      {t("Onayla")}
                    </AlertDialogAction>
                  </AlertDialogFooter>
                </AlertDialogContent>
              </AlertDialog>
              <ReasonDialog
                trigger={
                  <Button variant="outline" size="sm" className="text-destructive hover:text-destructive">
                    {t("Reddet")}
                  </Button>
                }
                title={t("{{name}} SSO isteği reddedilsin mi?", { name: row.tenant_name })}
                description={t("Gerekçe kurum sahibine sihirbazda gösterilir; düzeltip yeniden gönderebilir.")}
                confirmLabel={t("Reddet")}
                pendingLabel={t("Reddediliyor…")}
                pending={reject.isPending}
                error={reject.isError ? reject.error : null}
                onReset={() => reject.reset()}
                onConfirm={(reason, close) =>
                  reject.mutate(
                    { slug: row.tenant_slug, reason: reason.slice(0, 300) },
                    { onSuccess: () => (close(), toast.success(t("İstek reddedildi."))) }
                  )
                }
              />
            </>
          )}
          {row.live && (
            <ReasonDialog
              trigger={
                <Button variant="outline" size="sm" className="text-destructive hover:text-destructive">
                  {t("Keycloak'tan kaldır")}
                </Button>
              }
              title={t("{{name}} SSO bağlantısı kaldırılsın mı?", { name: row.tenant_name })}
              description={t(
                "Kurumun sağlayıcısıyla giriş hemen biter. SSO ile eklenen kullanıcılar kurumda kalır ama parola belirleyene kadar giremez."
              )}
              confirmLabel={t("Kaldır")}
              pendingLabel={t("Kaldırılıyor…")}
              pending={remove.isPending}
              error={remove.isError ? remove.error : null}
              onReset={() => remove.reset()}
              onConfirm={(reason, close) =>
                remove.mutate(
                  { slug: row.tenant_slug, reason: reason.slice(0, 300) },
                  { onSuccess: () => (close(), toast.success(t("SSO bağlantısı kaldırıldı."))) }
                )
              }
            />
          )}
        </div>
      </div>
      {error != null && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(error)}
        </p>
      )}
      {open &&
        (detail.isPending ? (
          <LoadingSkeleton rows={2} />
        ) : detail.isError ? (
          <ErrorState error={detail.error} onRetry={() => void detail.refetch()} />
        ) : cfg ? (
          <dl className="grid gap-x-6 gap-y-2 rounded-md bg-muted/50 p-3 text-[13px] sm:grid-cols-[max-content_1fr]">
            <dt className="text-muted-foreground">{t("Meta veri adresi")}</dt>
            <dd className="font-mono break-all" translate="no">
              {cfg.metadata_url}
            </dd>
            <dt className="text-muted-foreground">{t("Alan adı")}</dt>
            <dd>
              <span className="font-mono" translate="no">
                {cfg.domain}
              </span>{" "}
              <StatusBadge tone={cfg.domain_verified ? "success" : "warning"}>
                {cfg.domain_verified ? t("DNS ile doğrulandı") : t("Doğrulanmadı")}
              </StatusBadge>
            </dd>
            <dt className="text-muted-foreground">{t("DNS kaydı")}</dt>
            <dd className="font-mono break-all" translate="no">
              {detail.data.dns_name} TXT {detail.data.dns_value}
            </dd>
            {cfg.client_id && (
              <>
                <dt className="text-muted-foreground">{t("İstemci kimliği")}</dt>
                <dd className="font-mono break-all" translate="no">
                  {cfg.client_id} {cfg.has_secret ? t("(sır var)") : ""}
                </dd>
              </>
            )}
            <dt className="text-muted-foreground">{t("Talepler")}</dt>
            <dd className="font-mono break-all" translate="no">
              {cfg.email_claim} · {cfg.group_claim}
            </dd>
            <dt className="text-muted-foreground">{t("Grup eşlemesi")}</dt>
            <dd>{t("{{count}} kural", { count: Object.keys(cfg.group_map).length })}</dd>
            {cfg.review_note && (
              <>
                <dt className="text-muted-foreground">{t("Son not")}</dt>
                <dd>{cfg.review_note}</dd>
              </>
            )}
          </dl>
        ) : null)}
    </li>
  )
}
