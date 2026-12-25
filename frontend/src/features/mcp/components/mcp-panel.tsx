import { useState } from "react"
import { LockIcon, PlusIcon } from "lucide-react"
import { Trans, useTranslation } from "react-i18next"
import { cn } from "cn"
import { Button } from "@/components/ui/button"
import { useMcpConnections } from "../hooks/use-mcp"
import { ToolRulesPanel } from "@/features/mcp/components/tool-rules-panel"
import { AddConnectionDialog, type AddStep } from "@/features/mcp/components/mcp-panel/add-connection-dialog"
import { McpCatalog } from "@/features/mcp/components/mcp-panel/catalog-parts"
import { Connections } from "./mcp-panel/connections"

export type McpTab = "connections" | "catalog" | "rules"
/** Araçlar (docs/10, ADR-021): kurumun bağlantıları ve araçları; "Bağlantı ekle" tek akış (hazır sistem, kendi MCP
 * sunucun, REST API). */
export function McpPanel({ tab, onTab }: { tab: McpTab; onTab: (t: McpTab) => void }) {
  // Açık ekleme akışı ve başladığı adım (katalogdan gelince o kartın formu)
  const [adding, setAdding] = useState<AddStep | null>(null)
  const connections = useMcpConnections()
  const { t } = useTranslation()
  const pending = (connections.data ?? []).filter((c) => c.status === "pending").length
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="tablist" aria-label={t("Araçlar")} className="flex gap-1 rounded-lg bg-secondary p-1">
          {(
            [
              ["connections", `${t("Bağlantılarım")}${connections.data ? ` (${connections.data.length})` : ""}`],
              ["catalog", t("Hazır sistemler")],
              ["rules", t("Kurallar")],
            ] as const
          ).map(([value, label]) => (
            <button
              key={value}
              role="tab"
              type="button"
              aria-selected={tab === value}
              onClick={() => onTab(value)}
              className={cn(
                "h-9 rounded-md px-4 text-sm transition-[background-color,color,box-shadow] duration-150 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
                tab === value ? "bg-card font-medium shadow-xs" : "text-muted-foreground hover:text-foreground"
              )}
            >
              {label}
            </button>
          ))}
        </div>
        <Button onClick={() => setAdding("type")}>
          <PlusIcon aria-hidden /> {t("Bağlantı ekle")}
        </Button>
      </div>

      <div className="flex items-start gap-3 rounded-xl border bg-card p-4 text-sm shadow-xs">
        <LockIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
        <p className="text-muted-foreground">
          <Trans
            i18nKey="Riskli bağlantılar platform operatörünce onaylanır; hepsi yalnızca dışarıdaki genel adreslere, çıkış vekili üzerinden bağlanır. Asistanlar senin açtığın <b>okuma</b> araçlarını kullanır; <b>yazma</b> araçlarını ayrıca açarsan her işlemden önce sohbette kullanıcının onayını alır."
            components={{ b: <strong className="font-medium text-foreground" /> }}
          />
          {pending > 0 && " " + t("{{count}} bağlantın onay bekliyor.", { count: pending })}
        </p>
      </div>

      {tab === "rules" ? (
        <ToolRulesPanel />
      ) : tab === "catalog" ? (
        <McpCatalog
          onConnect={(card) => setAdding({ card })}
          onOwn={() => setAdding({ card: "ozel" })}
          onApi={() => setAdding("api")}
          onShowConnections={() => onTab("connections")}
        />
      ) : (
        <Connections onAdd={() => setAdding("type")} />
      )}

      {adding && (
        <AddConnectionDialog
          key={typeof adding === "string" ? adding : adding.card === "ozel" ? "ozel" : adding.card.slug}
          open
          initial={adding}
          onClose={() => setAdding(null)}
          onCatalog={() => {
            setAdding(null)
            onTab("catalog")
          }}
          onDone={() => {
            setAdding(null)
            onTab("connections")
          }}
        />
      )}
    </div>
  )
}
