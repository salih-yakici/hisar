import type { components } from "@/lib/api-types.gen"

export type Collection = components["schemas"]["CollectionOut"]
export type CollectionCreateIn = components["schemas"]["CollectionCreateIn"]
export type CollectionUpdateIn = components["schemas"]["CollectionUpdateIn"]
export type DocumentItem = components["schemas"]["DocumentOut"]
export type DocumentUpload = components["schemas"]["DocumentUploadOut"]
export type DocumentContent = components["schemas"]["DocumentContentOut"]
export type DocumentSection = components["schemas"]["DocumentSectionOut"]
export type DocumentStatus = "pending" | "processing" | "ready" | "failed"
export type CollectionImpact = components["schemas"]["CollectionImpactOut"]
export type Trash = components["schemas"]["TrashOut"]
export type CollectionAccess = "use" | "view" | "edit" | "delete"
export type SearchResult = components["schemas"]["SearchOut"]
export type SearchChunk = components["schemas"]["SearchChunkOut"]
export type ChatSource = components["schemas"]["ChatSourceOut"]
export type ChatStep = components["schemas"]["ChatStepOut"]
