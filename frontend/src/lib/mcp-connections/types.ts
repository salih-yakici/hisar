import type { components } from "@/lib/api-types.gen"

/** Kurumun MCP / REST bağlantısı (MCP ekranı, asistan formu, araç kuralları aynı tip). */
export type McpConnection = components["schemas"]["McpConnectionOut"]
/** MCP katalog kartı. */
export type McpCard = components["schemas"]["McpCatalogOut"]
