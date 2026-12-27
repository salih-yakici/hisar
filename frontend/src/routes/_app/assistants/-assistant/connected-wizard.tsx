/** Asistan formu + araç bağlama (ARC): form açık kalır, bağlama paneli üstünde açılır; bağlanan araç listeye gelir. */
import { type ComponentProps, useRef, useState } from "react"

import { AssistantWizard } from "@/features/assistants/components/assistant-wizard"
import { useMe } from "@/features/auth/hooks/use-me"
import { AddPanel } from "@/features/mcp/components/add-panel"
import { ConnectionPanel } from "@/features/mcp/components/connection-panel"
import { HealthBadge } from "@/features/mcp/components/health-badge"
import { useMcpConnections } from "@/features/mcp/hooks/use-mcp"
import type { McpConnection } from "@/features/mcp/types"
import { can } from "@/lib/permissions"

const health = ({ health: h }: McpConnection) =>
  h?.status === "unreachable" || h?.status === "auth_failed" ? <HealthBadge health={h} /> : null

export function ConnectedWizard(props: Omit<ComponentProps<typeof AssistantWizard>, "toolSource">) {
  const me = useMe()
  const connections = useMcpConnections()
  const [adding, setAdding] = useState(false)
  // Kaydolan REST API'nin ayrıntısı: uçları orada eklenir
  const [opened, setOpened] = useState<string | null>(null)
  const connection = connections.data?.find((c) => c.id === opened)
  // "Yeni araç bağla" formun içinde: ekleme panelinin ardından açılan ayrıntı kapanınca odak ona döner
  const opener = useRef<HTMLElement | null>(null)
  const add = () => {
    opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null
    setAdding(true)
  }
  const onAdd = can(me, "connections.manage") ? add : undefined
  return (
    <>
      <AssistantWizard {...props} toolSource={{ onAdd, health }} />
      {adding && (
        <AddPanel
          onClose={() => setAdding(false)}
          onDone={(created) => {
            setAdding(false)
            setOpened(created?.id ?? null)
          }}
        />
      )}
      {connection && (
        <ConnectionPanel connection={connection} usedBy={null} returnFocus={opener} onClose={() => setOpened(null)} />
      )}
    </>
  )
}
