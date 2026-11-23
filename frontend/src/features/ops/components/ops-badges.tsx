/** Kenar çubuğunda bekleyen onay sayıları (başvuru, MCP, SSO); yalnızca operatöre. */
import type { ReactNode } from "react"

import { useApplications, useMcpPending, useSsoQueue } from "../hooks"

export function OpsBadges({
  enabled,
  children,
}: {
  enabled: boolean
  children: (b: Record<string, number>) => ReactNode
}) {
  return enabled ? <Counted>{children}</Counted> : <>{children({})}</>
}

function Counted({ children }: { children: (b: Record<string, number>) => ReactNode }) {
  const applications = useApplications()
  const mcp = useMcpPending()
  const sso = useSsoQueue()
  return (
    <>
      {children({
        "/ops/applications": applications.data?.length ?? 0,
        "/ops/mcp": mcp.data?.length ?? 0,
        "/ops/sso": sso.data?.filter((r) => r.status === "submitted").length ?? 0,
      })}
    </>
  )
}
