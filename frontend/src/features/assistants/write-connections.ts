/** Sistem başına yazma izni (ARC): formda ve tanımda etkin küme; sunucunun `write_connections`'ı ile aynı kural. */
import type { WizardValues } from "@/features/assistants/schemas"
import type { Definition } from "@/features/assistants/types"
import type { McpConnection } from "@/lib/mcp-connections/types"

type Scope = Pick<Definition, "mcp" | "mcp_write" | "mcp_write_connections">

/** Yazmaya açık sistemler: `mcp_write` kapalıysa hiçbiri; liste yoksa (eski asistan) seçili hepsi. */
export function writableSystems({ mcp = [], mcp_write, mcp_write_connections: chosen }: Scope): string[] {
  if (!mcp_write) return []
  return chosen ? mcp.filter((slug) => chosen.includes(slug)) : [...mcp]
}

export type WriteValues = Pick<
  WizardValues,
  "mcp" | "mcp_write" | "mcp_write_connections" | "api_write" | "api_auto_tools"
>
type ToolSource = Pick<McpConnection, "slug" | "write_tools">

/** Seçim ya da izin değişti: liste açık yazılır (eskiler açık, yeni eklenen kapalı). Yazması kapanan sistemin araçları
 * otomatik listeden düşer; aynı adlı araç açık başka bir sistemde de varsa kalır. */
function rewrite(v: WriteValues, mcp: string[], open: string[], sources: readonly ToolSource[]): WriteValues {
  const writable = mcp.filter((slug) => open.includes(slug))
  const toolsOf = (slugs: readonly string[]) =>
    sources.filter((s) => slugs.includes(s.slug)).flatMap((s) => s.write_tools ?? [])
  const kept = toolsOf(writable)
  const closed = toolsOf(writableSystems(v).filter((slug) => !writable.includes(slug)))
  const auto = v.api_auto_tools.filter((tool) => kept.includes(tool) || !closed.includes(tool))
  return {
    mcp,
    mcp_write: writable.length > 0,
    mcp_write_connections: writable,
    // Otomatik listesi boşaldıysa kip onaylıya iner (sunucuyla aynı)
    api_write: v.api_write === "auto" && v.api_auto_tools.length > 0 && !auto.length ? "approve" : v.api_write,
    api_auto_tools: auto,
  }
}

export const withSystem = (v: WriteValues, slug: string, on: boolean, sources: readonly ToolSource[]) => {
  const rest = v.mcp.filter((x) => x !== slug)
  return rewrite(v, on ? [...rest, slug] : rest, writableSystems(v), sources)
}

export const withWrite = (v: WriteValues, slug: string, on: boolean, sources: readonly ToolSource[]) => {
  const rest = writableSystems(v).filter((x) => x !== slug)
  return rewrite(v, v.mcp, on ? [...rest, slug] : rest, sources)
}
