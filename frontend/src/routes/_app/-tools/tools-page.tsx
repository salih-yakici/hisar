/** Araçlar sayfası (ARC): araç listesi, hazır sistemler ve kurum kuralları; ekleme sağdan panelde. */
import { useRef, useState } from "react"
import { getRouteApi, useNavigate } from "@tanstack/react-router"
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useMe } from "@/features/auth/hooks/use-me"
import { AddPanel, type AddStep } from "@/features/mcp/components/add-panel"
import { McpCatalog } from "@/features/mcp/components/mcp-panel/catalog-parts"
import { ToolRulesPanel } from "@/features/mcp/components/tool-rules-panel"
import { useMcpConnections } from "@/features/mcp/hooks/use-mcp"
import { can } from "@/lib/permissions"
import { BUILTIN_TOOLS } from "./builtin-tools"
import { ToolList, TYPE_FILTERS } from "./tool-list"

const TABS = ["connections", "catalog", "rules"] as const

/** Eski `/mcp` adresi de bu şemayla okunur. `account` ve `code` hesap bağlama dönüşüdür (ADR-072): yönlenirken
 * kaybolmasın diye burada; sonucu `useAccountLinkResult` gösterir ve sorgudan siler. */
export const searchSchema = z.object({
  tab: z.enum(TABS).optional().catch(undefined),
  type: z.enum(TYPE_FILTERS).optional().catch(undefined), // listenin tür süzgeci
  account: z.string().max(20).optional().catch(undefined),
  code: z.string().max(100).optional().catch(undefined),
})

const route = getRouteApi("/_app/tools")

export function ToolsPage() {
  const { t } = useTranslation()
  const me = useMe()
  if (can(me, "connections.manage")) return <ManagedTools />
  return (
    <>
      <PageHeader title={t("Araçlar")} />
      <p className="text-muted-foreground">{t("Araçları kurum yöneticisi yönetir.")}</p>
    </>
  )
}

function ManagedTools() {
  const { t } = useTranslation()
  const { tab = "connections", type } = route.useSearch()
  const navigate = useNavigate({ from: "/tools" })
  const connections = useMcpConnections()
  // Açık ekleme paneli ve başladığı adım (Hazır sistemler sekmesinden gelince o kartın formu)
  const [adding, setAdding] = useState<AddStep | null>(null)
  // Ayrıntısı açık araç: bağlantı kimliği ya da yerleşik ad
  const [open, setOpen] = useState<string | null>(null)
  const addButton = useRef<HTMLButtonElement>(null)
  const go = (search: z.infer<typeof searchSchema>) => void navigate({ search, replace: true })
  const showList = () => go({ tab: "connections" })
  return (
    <>
      <PageHeader
        title={t("Araçlar")}
        description={t("Asistanlarının yapabildiği her şey burada. Bir kez bağla, istediğin asistanda aç.")}
        actions={
          <Button ref={addButton} onClick={() => setAdding("type")}>
            <PlusIcon aria-hidden /> {t("Araç ekle")}
          </Button>
        }
      />
      <Tabs value={tab} onValueChange={(v) => go({ tab: TABS.find((x) => x === v) })}>
        <TabsList className="max-w-full overflow-x-auto overflow-y-hidden">
          <TabsTrigger value="connections">
            {connections.data
              ? t("Araçlar ({{count}})", { count: connections.data.length + BUILTIN_TOOLS.length })
              : t("Araçlar")}
          </TabsTrigger>
          <TabsTrigger value="catalog">{t("Hazır sistemler")}</TabsTrigger>
          <TabsTrigger value="rules">{t("Kurallar")}</TabsTrigger>
        </TabsList>
        <TabsContent value="connections" className="pt-2">
          <ToolList
            type={type}
            onType={(next) => go({ tab, type: next })}
            open={open}
            onOpen={setOpen}
            onAdd={() => setAdding("type")}
            returnFocus={addButton}
          />
        </TabsContent>
        <TabsContent value="catalog" className="pt-2">
          <McpCatalog
            onConnect={(card) => setAdding({ card })}
            onOwn={() => setAdding({ card: "ozel" })}
            onApi={() => setAdding("api")}
            onShowConnections={showList}
          />
        </TabsContent>
        <TabsContent value="rules" className="pt-2">
          <ToolRulesPanel />
        </TabsContent>
      </Tabs>
      {adding && (
        <AddPanel
          initial={adding}
          onClose={() => setAdding(null)}
          onDone={(connection) => {
            setAdding(null)
            setOpen(connection?.id ?? null)
            showList()
          }}
        />
      )}
    </>
  )
}
