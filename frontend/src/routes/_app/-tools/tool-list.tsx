/** Araçlar listesi (ARC, Kabul 1): "Bağladıkların" ve "Yerleşik"; arama ve tür süzgeci; satır sağdan paneli açar. */
import { useState } from "react"
import type { ReactNode, RefObject } from "react"
import { BracesIcon, PlusIcon, ServerIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { FilterChips } from "@/components/shared/browse/filter-chips"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { SearchInput } from "@/components/shared/search-input"
import { Button } from "@/components/ui/button"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { useMe } from "@/features/auth/hooks/use-me"
import { ConnectionPanel } from "@/features/mcp/components/connection-panel"
import { ConnectionState } from "@/features/mcp/components/connection-state"
import { HealthSummary } from "@/features/mcp/components/health-summary"
import { VendorMark } from "@/features/mcp/components/mcp-panel/catalog-parts"
import { useMcpCatalog, useMcpConnections } from "@/features/mcp/hooks/use-mcp"
import { TOOL_TYPES, toolTypeOf } from "@/features/mcp/tool-type"
import type { McpConnection } from "@/features/mcp/types"
import { type Assistant, hasDefinition } from "@/lib/assistants/types"
import { can } from "@/lib/permissions"
import { matches } from "@/lib/text-search"
import { BuiltinState } from "./builtin-state"
import { BuiltinToolPanel } from "./builtin-tool-panel"
import { BUILTIN_TOOLS, useBuiltinStates } from "./builtin-tools"
import { ToolRow } from "./tool-row"
import { UsedBy } from "./used-by"

export const TYPE_FILTERS = ["catalog", "mcp", "api", "builtin"] as const
type TypeFilter = (typeof TYPE_FILTERS)[number]

export function ToolList({
  type,
  onType,
  open,
  onOpen,
  onAdd,
  returnFocus,
}: {
  type?: TypeFilter
  onType: (type: TypeFilter | undefined) => void
  /** Ayrıntısı açık araç: bağlantı kimliği ya da yerleşik ad */
  open: string | null
  onOpen: (id: string | null) => void
  onAdd: () => void
  /** Ekleme panelinin ardından açılan ayrıntı kapanınca odak buraya döner */
  returnFocus: RefObject<HTMLElement | null>
}) {
  const { t } = useTranslation()
  const me = useMe()
  const connections = useMcpConnections()
  const catalog = useMcpCatalog()
  const assistants = useAssistants(can(me, "studio.assistants.view"))
  const states = useBuiltinStates(me)
  const [query, setQuery] = useState("")

  /** Kişinin tanımını görebildiği, arşivde olmayan asistanlar; liste yoksa `null` */
  const usersOf = (uses: (d: Assistant["definition"]) => boolean) =>
    assistants.data?.filter(hasDefinition).filter((a) => !a.archived_at && uses(a.definition)) ?? null
  const usersOfConnection = (c: McpConnection) => usersOf((d) => (d.mcp ?? []).includes(c.slug))
  const cardOf = (c: McpConnection) =>
    toolTypeOf(c) === "catalog" ? catalog.data?.find((card) => card.slug === c.catalog_slug) : undefined
  const descriptionOf = (c: McpConnection) =>
    cardOf(c)?.description ??
    (c.operation_count ? `${t("{{count}} uç", { count: c.operation_count })} · ${c.url}` : c.url)
  const operationsOf = (c: McpConnection) => [...c.enabled_tools, ...(c.write_tools ?? [])]

  const bound = (connections.data ?? [])
    .filter((c) => !type || type === toolTypeOf(c))
    .filter((c) =>
      matches(query, c.name, c.url, t(TOOL_TYPES[toolTypeOf(c)]), cardOf(c)?.description, ...operationsOf(c))
    )
  const builtin = BUILTIN_TOOLS.filter(() => !type || type === "builtin").filter((x) =>
    matches(query, t(x.name), t(x.description), t("Yerleşik"), ...x.operations.map((o) => t(o.label)))
  )
  const filtered = !!type || query.trim() !== ""
  const showBound = type !== "builtin" && (!connections.isSuccess || bound.length > 0 || !filtered)
  const openConnection = connections.data?.find((c) => c.id === open)
  const openBuiltin = BUILTIN_TOOLS.find((x) => x.id === open)

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <SearchInput
          className="sm:max-w-xs"
          label={t("Araç ara")}
          placeholder={t("Araç ya da işlem ara")}
          value={query}
          onChange={setQuery}
        />
        <FilterChips
          label={t("Araç türü")}
          options={[
            { value: "", label: t("Hepsi") },
            { value: "catalog", label: t("Hazır sistemler") },
            { value: "mcp", label: t("MCP sunucuları") },
            { value: "api", label: t("REST API'ler") },
            { value: "builtin", label: t("Yerleşik") },
          ]}
          value={type ?? ""}
          onChange={(value) => onType(TYPE_FILTERS.find((x) => x === value))}
        />
      </div>

      {showBound && (
        <Section title={t("Bağladıkların")} actions={<HealthSummary connections={bound} />}>
          {bound.length > 0 ? (
            <ul className="divide-y border-t" aria-label={t("Bağladıkların")}>
              {bound.map((c) => (
                <ToolRow
                  key={c.id}
                  mark={<ConnectionMark connection={c} card={cardOf(c)} />}
                  name={c.name}
                  badges={[
                    { label: t(TOOL_TYPES[toolTypeOf(c)]), tone: "neutral" },
                    ...(c.hosting === "cloud" ? [{ label: t("Bulut"), tone: "warning" as const }] : []),
                  ]}
                  description={descriptionOf(c)}
                  state={<ConnectionState connection={c} />}
                  users={usersOfConnection(c)?.length ?? null}
                  onOpen={() => onOpen(c.id)}
                />
              ))}
            </ul>
          ) : (
            <div className="px-4 pb-4">
              {connections.isPending ? (
                <LoadingSkeleton rows={3} />
              ) : connections.isError ? (
                <ErrorState error={connections.error} onRetry={() => void connections.refetch()} />
              ) : (
                <EmptyState
                  description={t(
                    "Henüz bağladığın araç yok. Jira, Confluence gibi hazır bir sistemi, kendi MCP sunucunu ya da bir REST API'yi bağla."
                  )}
                  action={
                    <Button variant="outline" onClick={onAdd}>
                      <PlusIcon aria-hidden /> {t("İlk aracını bağla")}
                    </Button>
                  }
                />
              )}
            </div>
          )}
        </Section>
      )}

      {builtin.length > 0 && (
        <Section title={t("Yerleşik")} note={t("Hisar ile gelir, bağlantı gerekmez")}>
          <ul className="divide-y border-t" aria-label={t("Yerleşik")}>
            {builtin.map((x) => (
              <ToolRow
                key={x.id}
                mark={<x.icon aria-hidden className="size-4" />}
                name={t(x.name)}
                description={t(x.description)}
                state={<BuiltinState state={states[x.id]} />}
                users={usersOf(x.usedIn)?.length ?? null}
                onOpen={() => onOpen(x.id)}
              />
            ))}
          </ul>
        </Section>
      )}

      {!showBound && builtin.length === 0 && (
        <EmptyState
          description={t("Bu aramayla eşleşen araç yok.")}
          action={
            <Button
              variant="outline"
              onClick={() => {
                setQuery("")
                onType(undefined)
              }}
            >
              {t("Süzgeci temizle")}
            </Button>
          }
        />
      )}

      {openConnection && (
        <ConnectionPanel
          connection={openConnection}
          usedBy={<UsedBy assistants={usersOfConnection(openConnection)} />}
          returnFocus={returnFocus}
          onClose={() => onOpen(null)}
        />
      )}
      {openBuiltin && (
        <BuiltinToolPanel
          tool={openBuiltin}
          state={states[openBuiltin.id]}
          usedBy={<UsedBy assistants={usersOf(openBuiltin.usedIn)} />}
          onClose={() => onOpen(null)}
        />
      )}
    </div>
  )
}

function ConnectionMark({
  connection,
  card,
}: {
  connection: McpConnection
  card?: { vendor: string; logo?: string | null }
}) {
  if (card) return <VendorMark card={card} />
  const Icon = connection.kind === "api" ? BracesIcon : ServerIcon
  return <Icon aria-hidden className="size-4" />
}

function Section({
  title,
  note,
  actions,
  children,
}: {
  title: string
  note?: string
  actions?: ReactNode
  children: ReactNode
}) {
  return (
    <section className="overflow-hidden rounded-xl border bg-card shadow-xs">
      <div className="flex flex-wrap items-baseline gap-x-3 px-4 py-3">
        <h2 className="text-card-title font-semibold">{title}</h2>
        {note && <span className="text-label text-muted-foreground">{note}</span>}
        {actions}
      </div>
      {children}
    </section>
  )
}
