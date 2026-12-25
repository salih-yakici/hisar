/** Bağlantının işlemleri: MCP'de açılmış araçların adları; REST API'de bütün uçlar, kapalı olanlar işaretli. */
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { KINDS } from "@/features/mcp/components/api-connection/operation-picker"
import { HealthBadge } from "@/features/mcp/components/health-badge"
import { useApiDetail } from "@/features/mcp/hooks/use-mcp"
import type { McpConnection } from "@/features/mcp/types"

const ROW = "flex flex-wrap items-start justify-between gap-x-3 gap-y-1 py-2.5"

export function OperationList({ connection }: { connection: McpConnection }) {
  return connection.kind === "api" ? <ApiOperations connection={connection} /> : <OpenTools connection={connection} />
}

function OpenTools({ connection }: { connection: McpConnection }) {
  const { t } = useTranslation()
  const open = [
    ...connection.enabled_tools.map((name) => ({ name, kind: KINDS.read })),
    ...(connection.write_tools ?? []).map((name) => ({ name, kind: KINDS.write })),
  ]
  return (
    <section className="flex flex-col gap-1">
      <h3 className="text-sm font-medium">{t("Açık işlemler ({{count}})", { count: open.length })}</h3>
      {open.length === 0 ? (
        <p className="text-label text-muted-foreground">
          {connection.status === "approved"
            ? t("Henüz işlem açılmadı. “İşlemleri düzenle” ile asistanların kullanacaklarını seç.")
            : connection.status === "pending"
              ? t("Operatör onaylayınca işlemler sunucudan okunur ve kullanılacakları seçersin.")
              : t("Reddedilen bağlantının işlemleri kullanılamaz.")}
        </p>
      ) : (
        <ul className="flex flex-col divide-y">
          {open.map(({ name, kind }) => (
            <li key={name} className={ROW}>
              <span className="min-w-0 font-mono text-label break-all" translate="no">
                {name}
              </span>
              <StatusBadge tone={kind.tone}>{t(kind.label)}</StatusBadge>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

function ApiOperations({ connection }: { connection: McpConnection }) {
  const { t } = useTranslation()
  const detail = useApiDetail(connection.id)
  if (detail.isPending) return <LoadingSkeleton rows={2} />
  if (detail.isError) return <ErrorState error={detail.error} onRetry={() => void detail.refetch()} />
  const isOpen = (name: string) =>
    connection.enabled_tools.includes(name) || (connection.write_tools ?? []).includes(name)
  return (
    <section className="flex flex-col gap-1">
      <h3 className="text-sm font-medium">{t("Uçlar ({{count}})", { count: detail.data.operations.length })}</h3>
      <ul className="flex flex-col divide-y">
        {detail.data.operations.map((op) => (
          <li key={op.name} className={ROW}>
            <div className="flex min-w-0 flex-1 basis-60 flex-col gap-0.5">
              <span className="font-mono text-label break-all" translate="no">
                <span className="font-medium">{op.method.toUpperCase()}</span> {op.path}
              </span>
              <span className="text-label break-words text-muted-foreground">{op.description}</span>
            </div>
            <span className="flex flex-wrap gap-1.5">
              {op.health && <HealthBadge health={op.health} />}
              <StatusBadge tone={KINDS[op.kind].tone}>{t(KINDS[op.kind].label)}</StatusBadge>
              {op.kind !== "destructive" && !isOpen(op.name) && <StatusBadge tone="neutral">{t("Kapalı")}</StatusBadge>}
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}
