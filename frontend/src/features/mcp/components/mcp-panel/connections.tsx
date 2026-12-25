/** Kurumun bağlantıları: liste, durum, araçlar, kimlik bilgisi, silme. */
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { formatDate } from "@/lib/format"
import { useMcpConnections } from "../../hooks/use-mcp"
import { ConnectionActions } from "@/features/mcp/components/connection-actions"
import { PROVISION, STATUS } from "@/features/mcp/connection-status"

export function Connections({ onAdd }: { onAdd: () => void }) {
  const connections = useMcpConnections()
  const { t } = useTranslation()
  if (connections.isPending) return <LoadingSkeleton rows={3} />
  if (connections.isError) return <ErrorState error={connections.error} onRetry={() => connections.refetch()} />
  if (connections.data.length === 0) {
    return (
      <EmptyState
        description={t(
          "Henüz bağlantın yok. Jira, Confluence gibi hazır bir sistemi, kendi MCP sunucunu ya da bir REST API'yi bağla."
        )}
        action={
          <Button onClick={onAdd}>
            <PlusIcon aria-hidden /> {t("Bağlantı ekle")}
          </Button>
        }
      />
    )
  }
  return (
    <ul className="flex flex-col divide-y rounded-xl border bg-card shadow-xs" aria-label={t("Bağlantılar")}>
      {connections.data.map((c) => (
        <li key={c.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 p-4">
          <div className="flex min-w-0 flex-1 basis-60 flex-col gap-1">
            <span className="flex flex-wrap items-center gap-2">
              <span className="font-medium">{c.name}</span>
              {c.provision_status === "ready" ? (
                <StatusBadge tone={STATUS[c.status].tone}>{t(STATUS[c.status].label)}</StatusBadge>
              ) : (
                <StatusBadge tone={PROVISION[c.provision_status].tone}>
                  {t(PROVISION[c.provision_status].label)}
                </StatusBadge>
              )}
              {c.hosting === "cloud" && <StatusBadge tone="warning">{t("Bulut")}</StatusBadge>}
              {c.kind === "api" && <StatusBadge tone="neutral">{t("REST API")}</StatusBadge>}
              {c.identity_mode === "user" && <StatusBadge tone="neutral">{t("Kişisel hesap")}</StatusBadge>}
              {c.identity_mode === "mixed" && <StatusBadge tone="neutral">{t("Karma hesap")}</StatusBadge>}
            </span>
            <span className="truncate font-mono text-xs text-muted-foreground" translate="no">
              {c.url}
            </span>
            {c.linked_users != null && (
              <span className="text-xs text-muted-foreground">
                {t("{{count}} kişi kendi hesabını bağladı", { count: c.linked_users })}
              </span>
            )}
            <span className="text-xs text-muted-foreground">
              {c.allowed_groups?.length
                ? t("Kullananlar: {{groups}}", { groups: c.allowed_groups.join(", ") })
                : t("Kullananlar: kurumdaki herkes")}
            </span>
            {c.context && (
              <span className="text-xs break-words whitespace-pre-line text-muted-foreground">
                {t("Bağlam: {{context}}", { context: c.context })}
              </span>
            )}
            <span className="text-xs text-muted-foreground">
              {c.status === "approved"
                ? c.enabled_tools.length || c.write_tools?.length
                  ? [
                      c.enabled_tools.length && t("Açık araçlar: {{tools}}", { tools: c.enabled_tools.join(", ") }),
                      c.write_tools?.length && t("Onaylı yazma: {{tools}}", { tools: c.write_tools.join(", ") }),
                    ]
                      .filter(Boolean)
                      .join(" · ")
                  : t("Henüz araç açılmadı")
                : c.status === "rejected"
                  ? t("Gerekçe: {{note}}", { note: c.review_note ?? "—" })
                  : c.review_note
                    ? t("Başvuru: {{date}} · {{note}}", { date: formatDate(c.created_at), note: c.review_note })
                    : t("Başvuru: {{date}}", { date: formatDate(c.created_at) })}
            </span>
          </div>
          <ConnectionActions connection={c} />
        </li>
      ))}
    </ul>
  )
}
