/** Bağlı hesaplarım (ADR-072, KK3): kişisel hesapla çalışan bağlantılar — bağla / kaldır. Belirteç görünmez. */
import { useState } from "react"
import { LinkIcon, UnlinkIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { startAccountLink } from "@/lib/account-link/api"
import { errorMessage } from "@/lib/errors"
import { formatDate } from "@/lib/format"
import { useMyLinks, useUnlinkAccount } from "../hooks/use-mcp"
import type { McpMyLink } from "../types"

export function MyLinks() {
  const links = useMyLinks()
  const { t } = useTranslation()
  if (links.isPending) return <LoadingSkeleton rows={2} />
  if (links.isError) return <ErrorState error={links.error} onRetry={() => links.refetch()} />
  if (links.data.length === 0) {
    return (
      <EmptyState
        description={t(
          "Kurumunda kişisel hesapla çalışan bağlantı yok. Yöneticin bir sistemi “Her kullanıcı kendi hesabı” kipinde bağlarsa burada görünür."
        )}
      />
    )
  }
  return (
    <ul className="flex flex-col divide-y rounded-xl border bg-card shadow-xs" aria-label={t("Bağlı hesaplarım")}>
      {links.data.map((l) => (
        <Row key={l.connection_id} link={l} />
      ))}
    </ul>
  )
}

function Row({ link }: { link: McpMyLink }) {
  const { t } = useTranslation()
  const unlink = useUnlinkAccount()
  const [busy, setBusy] = useState(false)
  const connect = async () => {
    setBusy(true)
    try {
      await startAccountLink({ connection_id: link.connection_id })
    } catch (e) {
      toast.error(errorMessage(e))
      setBusy(false)
    }
  }
  const remove = async () => {
    try {
      await unlink.mutateAsync(link.connection_id)
    } catch (e) {
      toast.error(errorMessage(e))
      return
    }
    toast.success(t("“{{name}}” hesabın kaldırıldı.", { name: link.name }))
  }
  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-2 p-4">
      <div className="flex min-w-0 flex-1 basis-60 flex-col gap-1">
        <span className="flex flex-wrap items-center gap-2">
          <span className="font-medium">{link.name}</span>
          {link.linked_at ? (
            <StatusBadge tone="success">{t("Bağlı")}</StatusBadge>
          ) : (
            <StatusBadge tone="neutral">{t("Bağlı değil")}</StatusBadge>
          )}
        </span>
        <span className="text-xs text-muted-foreground">
          {link.linked_at
            ? t("{{date}} tarihinde bağladın. İşlemler senin hesabınla yapılır.", { date: formatDate(link.linked_at) })
            : link.identity_mode === "mixed"
              ? t("Okuma herkese açık; yazma işlemleri için kendi hesabını bağla.")
              : t("Bu sistemin araçları için kendi hesabını bağla.")}
        </span>
      </div>
      {link.linked_at ? (
        <Button
          size="sm"
          variant="ghost"
          onClick={() => void remove()}
          disabled={unlink.isPending}
          aria-label={t("{{name}} hesabımı kaldır", { name: link.name })}
        >
          <UnlinkIcon aria-hidden /> {unlink.isPending ? t("Kaldırılıyor…") : t("Kaldır")}
        </Button>
      ) : (
        <Button size="sm" variant="outline" onClick={() => void connect()} disabled={busy}>
          <LinkIcon aria-hidden /> {busy ? t("Yönlendiriliyor…") : t("Hesabımı bağla")}
        </Button>
      )}
    </li>
  )
}
