/**
 * Portal konuşma geçmişi ve sohbet çağrısı (ADR-032): tipler, sorgu anahtarları, istekler. Özellikler arası ortak
 * (asistanlar, koleksiyonlar, Sohbet) olduğu için ortak katmanda (F1 K1 a); hook'lar `hooks.ts`.
 */
import { queryOptions } from "@tanstack/react-query"

import { api, apiUpload } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"
import { apiStream, type StreamEvent } from "@/lib/api-client"
import type { ChatDecision, ChatProgress, ChatReply, ChatSourceRef, ChatStepRef } from "@/lib/chat/types"
import { setToolLabels, type ToolLabels } from "@/lib/tool-labels"
import { STALE } from "@/lib/query-timing"

const chatKeys = {
  toolLabels: ["mcp", "tool-labels"] as const,
  myUsage: ["usage", "me"] as const,
  secondApproval: (actionId: string) => ["actions", actionId, "second-approval"] as const,
}

export type Conversation = components["schemas"]["ConversationOut"]
type ConversationDetail = components["schemas"]["ConversationDetailOut"]
export type MessageFeedback = components["schemas"]["FeedbackOut"]
export type FeedbackInput = components["schemas"]["FeedbackIn"]
export type AttachmentRef = components["schemas"]["AttachmentOut"]
/** Genel hedefte `projectId`: kişisel projenin sohbeti (KPA); yeni sohbet o projede açılır. */
export type ConversationTarget =
  { kind: "assistant" | "collection"; id: string } | { kind: "general"; projectId?: string }

/** Kayıtlı cevabın adımlarına başvuru: sayı ve süre konuşmayla, adımlar tıklanınca gelir. */
export interface StoredStepsRef {
  conversationId: string
  seq: number
  count: number
  ms?: number | null
}

/** Sohbet ekranındaki bir tur (ChatConversation ile aynı biçim). Kayıtlı cevapta sıra ve kullanıcının kendi
 * geri bildirimi de gelir (ADR-036); `stored`: saklanan adımları (yoksa satır çıkmaz, KAY). */
export type ChatTurn =
  | { role: "user"; content: string; attachments?: AttachmentRef[] }
  | {
      role: "assistant"
      content: string
      result: ChatReply
      feedback?: MessageFeedback | null
      stored?: StoredStepsRef
    }

const targetQuery = (t: ConversationTarget) =>
  t.kind === "general"
    ? t.projectId
      ? `project_id=${encodeURIComponent(t.projectId)}`
      : "kind=general"
    : t.kind === "assistant"
      ? `assistant_id=${encodeURIComponent(t.id)}`
      : `collection_id=${encodeURIComponent(t.id)}`
const chatPath = (t: ConversationTarget) =>
  t.kind === "general"
    ? "/chat"
    : t.kind === "assistant"
      ? `/assistants/${encodeURIComponent(t.id)}/chat`
      : `/collections/${encodeURIComponent(t.id)}/chat`

export const conversationKeys = {
  list: (t: ConversationTarget) =>
    ["conversations", t.kind, t.kind === "general" ? (t.projectId ?? "") : t.id] as const,
  all: ["conversations", "all"] as const,
  detail: (id: string) => ["conversation", id] as const,
  root: ["conversations"] as const,
  steps: (id: string, seq: number) => ["conversation", id, "steps", seq] as const,
}

/** Sohbet ekranının geçmişi (ADR-037): bütün hedeflerdeki kendi konuşmaların, hedef adıyla. */
export const myConversationsQueryOptions = queryOptions({
  queryKey: conversationKeys.all,
  queryFn: ({ signal }) => api.get<Conversation[]>("/conversations", { signal }),
})

/** Kayıtlı konuşmanın hedefi (geçmişten açarken); proje sohbetinde projesiyle. */
export function targetOf(c: Conversation): ConversationTarget {
  return c.target_kind === "general" || !c.target_id
    ? c.project_id
      ? { kind: "general", projectId: c.project_id }
      : { kind: "general" }
    : { kind: c.target_kind as "assistant" | "collection", id: c.target_id }
}

export const conversationsQueryOptions = (t: ConversationTarget) =>
  queryOptions({
    queryKey: conversationKeys.list(t),
    queryFn: ({ signal }) => api.get<Conversation[]>(`/conversations?${targetQuery(t)}`, { signal }),
  })

export const conversationQueryOptions = (id: string) =>
  queryOptions({
    queryKey: conversationKeys.detail(id),
    queryFn: ({ signal }) => api.get<ConversationDetail>(`/conversations/${encodeURIComponent(id)}`, { signal }),
  })

/** Kendi cevabının araç adımları (KAY); kayıt değişmez, bir kez istenir. */
export const messageStepsQueryOptions = ({ conversationId, seq }: StoredStepsRef) =>
  queryOptions({
    queryKey: conversationKeys.steps(conversationId, seq),
    queryFn: ({ signal }) =>
      api.get<ChatStepRef[]>(`/conversations/${encodeURIComponent(conversationId)}/messages/${seq}/steps`, { signal }),
    staleTime: STALE.immutable,
  })

/** Sohbete dosya ekle (ADR-038): metni çıkarılır; iletiyle gönderilince konuşmaya bağlanır. `raw`: hedef asistanda
 * kod çalıştırma açık (ADR-042) — ham dosya da kısa süre saklanır ve sandbox'a girer. */
export const uploadAttachment = (file: File, raw = false) =>
  apiUpload<AttachmentRef>(raw ? "/chat/attachments?raw=true" : "/chat/attachments", file)
/** Gönderilmemiş eki kaldır. */
export const deleteAttachment = (id: string) => api.delete<void>(`/chat/attachments/${encodeURIComponent(id)}`)

/** Yeni soru: geçmiş sunucudan; `conversationId` yoksa yeni konuşma açılır (yanıtta kimliği gelir). Proje yalnızca
 * yeni sohbette gider (`project_id`); devamda proje sunucuda konuşmanın kendisinden okunur (KPA). */
export function sendConversationMessage({
  target,
  message,
  conversationId,
  onProgress,
  attachmentIds = [],
  action,
  signal,
}: {
  target: ConversationTarget
  message: string
  conversationId: string | null
  onProgress?: (p: ChatProgress) => void
  attachmentIds?: string[]
  /** Onay kartındaki karar (ADR-040); yalnızca kayıtlı asistan konuşmasında */
  action?: ChatDecision
  signal?: AbortSignal
}): Promise<ChatReply> {
  const body = {
    message,
    ...(conversationId ? { conversation_id: conversationId } : {}),
    ...(!conversationId && target.kind === "general" && target.projectId ? { project_id: target.projectId } : {}),
    ...(attachmentIds.length ? { attachment_ids: attachmentIds } : {}),
    ...(action ? { action } : {}),
  }
  const path = chatPath(target)
  return onProgress ? streamChat(`${path}/stream`, body, onProgress, signal) : api.post<ChatReply>(path, body)
}

/** Saklanan iletiler → sohbet turları (kaynaklar atıflarla yeniden bağlanır; adımlar ayrı gelir, `stored`). */
export function turnsOf(detail: ConversationDetail): ChatTurn[] {
  return detail.messages.map((m) =>
    m.role === "user"
      ? { role: "user", content: m.content, attachments: m.attachments ?? [] }
      : {
          role: "assistant",
          content: m.content,
          result: {
            answer: m.content,
            duration_ms: 0, // saklanan iletide süre yok; ölçü satırı atlar
            sources: m.sources as ChatSourceRef[],
            steps: [],
            message_seq: m.seq,
            pending_action: m.pending_action ?? null,
            action: m.action ?? null,
            files: m.files ?? [],
          },
          feedback: m.feedback ?? null,
          ...(m.step_count && {
            stored: { conversationId: detail.conversation.id, seq: m.seq, count: m.step_count, ms: m.steps_ms },
          }),
        }
  )
}

/** `signal` kesilirse akış durur (Durdur): portal-api ve agent-service koşuyu bırakır, tur kaydedilmez. */
export function streamChat(
  path: string,
  body: unknown,
  onProgress: (p: ChatProgress) => void,
  signal?: AbortSignal
): Promise<ChatReply> {
  return apiStream<ChatReply>(
    path,
    body,
    (e: StreamEvent) => {
      if (e.type === "delta") onProgress({ kind: "delta", text: e.text })
      else if (e.type === "queued") onProgress({ kind: "queued", position: e.position, code: e.reason === "code" })
      else if (e.type === "status") onProgress({ kind: "status", text: e.text })
      else if (e.type === "step")
        onProgress({
          kind: "step",
          step: {
            tool: e.tool,
            ok: e.ok,
            arguments: e.arguments,
            error: e.error ?? null,
            pending: e.pending ?? false,
            message: e.message ?? null,
            count: e.count ?? null,
            empty: e.empty ?? false,
            dry_run: e.dry_run ?? false,
            link: e.link ?? null,
            output: e.output ?? null,
            duration_ms: e.duration_ms ?? null,
            catalog: e.catalog ?? null,
            title: e.title ?? null,
          },
        })
    },
    signal
  )
}

/** Araçların okunur adları, katalogdan (adım, onay kartı); gelince çözümleyiciye yazılır (lib/tool-labels). */
export const toolLabelsQueryOptions = queryOptions({
  queryKey: chatKeys.toolLabels,
  queryFn: async ({ signal }) => {
    const loaded = await api.get<ToolLabels>("/mcp/tool-labels", { signal })
    setToolLabels(loaded)
    return loaded
  },
  staleTime: STALE.immutable,
})

/** Kişinin bu ayki token kullanımı ve aylık sınırı (KK): sohbette sınıra yaklaşınca uyarı. */
type MyUsage = components["schemas"]["MyUsageOut"]
export const myUsageQueryOptions = queryOptions({
  queryKey: chatKeys.myUsage,
  queryFn: ({ signal }) => api.get<MyUsage>("/usage/me", { signal }),
  staleTime: STALE.short,
})

/** Asistan işleminin ikinci onayı (KK-B): isteyenin kartı durumu okur ve isteği gönderir. */
type SecondApproval = components["schemas"]["SecondApprovalOut"]
export const secondApprovalQueryOptions = (actionId: string) =>
  queryOptions({
    queryKey: chatKeys.secondApproval(actionId),
    queryFn: ({ signal }) =>
      api.get<SecondApproval>(`/actions/${encodeURIComponent(actionId)}/second-approval`, { signal }),
  })
export const requestSecondApproval = ({ actionId, note }: { actionId: string; note?: string }) =>
  api.post<SecondApproval>(`/actions/${encodeURIComponent(actionId)}/second-approval`, { note: note || null })
