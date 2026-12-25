/** Bağlantının listede görünen türü: hazır sistem, kendi MCP sunucusu ya da REST API. */
import { OWN_SERVER } from "@/features/mcp/connection-status"
import type { McpConnection } from "@/features/mcp/types"
import { k } from "@/lib/i18n"

export type ToolType = "catalog" | "mcp" | "api"

export const TOOL_TYPES: Record<ToolType, string> = {
  catalog: k("Hazır sistem"),
  mcp: k("MCP sunucusu"),
  api: k("REST API"),
}

export const toolTypeOf = (c: Pick<McpConnection, "kind" | "catalog_slug">): ToolType =>
  c.kind === "api" ? "api" : c.catalog_slug && c.catalog_slug !== OWN_SERVER ? "catalog" : "mcp"
