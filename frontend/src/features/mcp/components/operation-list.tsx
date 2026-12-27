/** Bağlantının işlemleri: MCP'de açılmış araçların adları; REST API'de bütün uçlar, kapalı olanlar işaretli. */
import { ChevronRightIcon, PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { KINDS } from "@/features/mcp/components/api-connection/operation-picker"
import { HealthBadge } from "@/features/mcp/components/health-badge"
import { isOpenTool } from "@/features/mcp/connection-status"
import { useApiDetail } from "@/features/mcp/hooks/use-mcp"
import type { ApiOperation, McpConnection } from "@/features/mcp/types"

const ROW = "flex flex-wrap items-start justify-between gap-x-3 gap-y-1 py-2.5"

interface Props {
  connection: McpConnection
  /** REST ucunun formunu açar; `null` yeni uç */
  onEdit: (operation: ApiOperation | null) => void
  /** Formundan dönülen uç (`null` yeni uç): odak onun düğmesine gelir */
  returnTo?: string | null
}

export function OperationList({ connection, onEdit, returnTo }: Props) {
  if (connection.kind === "api") return <ApiOperations connection={connection} onEdit={onEdit} returnTo={returnTo} />
  return <OpenTools connection={connection} />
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

/** REST uçları: satır uç formunu açar. */
function ApiOperations({ connection, onEdit, returnTo }: Props) {
  const { t } = useTranslation()
  const detail = useApiDetail(connection.id)
  if (detail.isPending) return <LoadingSkeleton rows={2} />
  if (detail.isError) return <ErrorState error={detail.error} onRetry={() => void detail.refetch()} />
  const { operations } = detail.data
  return (
    <section className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-medium">{t("Uçlar ({{count}})", { count: operations.length })}</h3>
        <Button size="sm" autoFocus={returnTo === null} onClick={() => onEdit(null)}>
          <PlusIcon aria-hidden /> {t("Uç ekle")}
        </Button>
      </div>
      {operations.length === 0 ? (
        <p className="rounded-xl border p-4 text-label text-muted-foreground">
          {t("Henüz uç yok. İlk ucu ekle; asistanlar bu API'yi uçları üzerinden kullanır.")}
        </p>
      ) : (
        <ul className="flex flex-col divide-y overflow-hidden rounded-xl border" aria-label={t("Uçlar")}>
          {operations.map((op) => (
            <li key={op.name}>
              <button
                type="button"
                autoFocus={returnTo === op.name}
                onClick={() => onEdit(op)}
                className="flex w-full items-center gap-3 px-3 py-2.5 text-left transition-[background-color] duration-150 outline-none hover:bg-accent/40 focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset"
              >
                <span className="flex min-w-0 flex-1 flex-wrap items-start justify-between gap-x-3 gap-y-1.5">
                  <span className="flex min-w-0 flex-1 basis-60 flex-col gap-0.5">
                    <span className="font-mono text-label break-all" translate="no">
                      <span className="font-medium">{op.method.toUpperCase()}</span> {op.path}
                    </span>
                    <span className="text-label break-words text-muted-foreground">{op.description}</span>
                  </span>
                  <span className="flex flex-wrap gap-1.5">
                    {op.health && <HealthBadge health={op.health} />}
                    <StatusBadge tone={KINDS[op.kind].tone}>{t(KINDS[op.kind].label)}</StatusBadge>
                    {op.kind !== "destructive" && !isOpenTool(connection, op.name) && (
                      <StatusBadge tone="neutral">{t("Kapalı")}</StatusBadge>
                    )}
                  </span>
                </span>
                <ChevronRightIcon aria-hidden className="size-4 shrink-0 text-muted-foreground" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
