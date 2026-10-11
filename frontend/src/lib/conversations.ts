/**
 * Portal konuşma geçmişi (ADR-032): asistan, koleksiyon ve genel asistan (ADR-037) sohbetleri sunucuda saklanır,
 * yalnızca sahibi görür.
 * Özellikler arası ortak (asistanlar + koleksiyonlar) olduğu için lib'te; bileşenler veriyi bu hook'larla alır.
 */
import { useRef, useState } from "react"
import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { api, apiUpload } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"
import type { ChatDecision, ChatProgress, ChatReply, ChatSourceRef } from "@/lib/chat"
import { streamChat } from "@/lib/chat-stream"

export type Conversation = components["schemas"]["ConversationOut"]
export type ConversationDetail = components["schemas"]["ConversationDetailOut"]
export type MessageFeedback = components["schemas"]["FeedbackOut"]
export type FeedbackInput = components["schemas"]["FeedbackIn"]
export type AttachmentRef = components["schemas"]["AttachmentOut"]
export type ConversationTarget = { kind: "assistant" | "collection"; id: string } | { kind: "general" }

/** Sohbet ekranındaki bir tur (ChatConversation ile aynı biçim). Kayıtlı cevapta sıra ve kullanıcının kendi
 * geri bildirimi de gelir (ADR-036). */
export type ChatTurn =
  | { role: "user"; content: string; attachments?: AttachmentRef[] }
  | { role: "assistant"; content: string; result: ChatReply; feedback?: MessageFeedback | null }

const targetQuery = (t: ConversationTarget) =>
  t.kind === "general"
    ? "kind=general"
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
  list: (t: ConversationTarget) => ["conversations", t.kind, t.kind === "general" ? "" : t.id] as const,
  all: ["conversations", "all"] as const,
  detail: (id: string) => ["conversation", id] as const,
}

/** Sohbet ekranının geçmişi (ADR-037): bütün hedeflerdeki kendi konuşmaların, hedef adıyla. */
export const myConversationsQueryOptions = queryOptions({
  queryKey: conversationKeys.all,
  queryFn: ({ signal }) => api.get<Conversation[]>("/conversations", { signal }),
})

export function useMyConversations() {
  return useQuery(myConversationsQueryOptions)
}

/** Kayıtlı konuşmanın hedefi (geçmişten açarken). */
export function targetOf(c: Conversation): ConversationTarget {
  return c.target_kind === "general" || !c.target_id
    ? { kind: "general" }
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

/** Sohbete dosya ekle (ADR-038): metni çıkarılır; iletiyle gönderilince konuşmaya bağlanır. `raw`: hedef asistanda
 * kod çalıştırma açık (ADR-042) — ham dosya da kısa süre saklanır ve sandbox'a girer. */
export const uploadAttachment = (file: File, raw = false) =>
  apiUpload<AttachmentRef>(raw ? "/chat/attachments?raw=true" : "/chat/attachments", file)
/** Gönderilmemiş eki kaldır. */
export const deleteAttachment = (id: string) => api.delete<void>(`/chat/attachments/${encodeURIComponent(id)}`)

/** Yeni soru: geçmiş sunucudan; `conversationId` yoksa yeni konuşma açılır (yanıtta kimliği gelir). */
export function sendConversationMessage({
  target,
  message,
  conversationId,
  onProgress,
  attachmentIds = [],
  action,
}: {
  target: ConversationTarget
  message: string
  conversationId: string | null
  onProgress?: (p: ChatProgress) => void
  attachmentIds?: string[]
  /** Onay kartındaki karar (ADR-040); yalnızca kayıtlı asistan konuşmasında */
  action?: ChatDecision
}): Promise<ChatReply> {
  const body = {
    message,
    ...(conversationId ? { conversation_id: conversationId } : {}),
    ...(attachmentIds.length ? { attachment_ids: attachmentIds } : {}),
    ...(action ? { action } : {}),
  }
  const path = chatPath(target)
  return onProgress ? streamChat(`${path}/stream`, body, onProgress) : api.post<ChatReply>(path, body)
}

/** Saklanan iletiler → sohbet turları (kaynaklar atıflarla yeniden bağlanır; adımlar saklanmaz). */
export function turnsOf(detail: ConversationDetail): ChatTurn[] {
  return detail.messages.map((m) =>
    m.role === "user"
      ? { role: "user", content: m.content, attachments: m.attachments ?? [] }
      : {
          role: "assistant",
          content: m.content,
          result: {
            answer: m.content,
            sources: m.sources as ChatSourceRef[],
            steps: [],
            message_seq: m.seq,
            pending_action: m.pending_action ?? null,
            action: m.action ?? null,
            files: m.files ?? [],
          },
          feedback: m.feedback ?? null,
        }
  )
}

/**
 * Bir hedefin (asistan / koleksiyon) konuşmalı sohbet durumu: liste, seçili konuşma, yeni sohbet, gönderme.
 * `chatKey` yalnızca kullanıcı başka konuşma açınca ya da yeni sohbet başlatınca değişir (sohbet bileşeni
 * yeniden kurulur); gönderimle açılan konuşmada değişmez — ekrandaki turlar korunur.
 */
export function useConversationChat(target: ConversationTarget, initialId: string | null = null) {
  const queryClient = useQueryClient()
  const list = useQuery(conversationsQueryOptions(target))
  const [selected, setSelected] = useState<string | null>(initialId)
  const [chatKey, setChatKey] = useState(initialId ? `c-${initialId}` : "yeni-0")
  const activeRef = useRef<string | null>(initialId)
  const [activeId, setActiveId] = useState<string | null>(initialId)
  const detail = useQuery({ ...conversationQueryOptions(selected ?? ""), enabled: selected !== null })

  // Hedefin listesi ve Sohbet ekranının bütün konuşmalar listesi birlikte tazelenir
  const refreshList = () => queryClient.invalidateQueries({ queryKey: ["conversations"] })
  const activate = (id: string | null) => {
    activeRef.current = id
    setActiveId(id)
  }
  const open = (id: string) => {
    setSelected(id)
    activate(id)
    setChatKey(`c-${id}`)
  }
  const startNew = () => {
    setSelected(null)
    activate(null)
    setChatKey(`yeni-${Date.now()}`)
  }
  const send = async (
    message: string,
    onProgress?: (p: ChatProgress) => void,
    attachmentIds: string[] = [],
    action?: ChatDecision
  ) => {
    const reply = await sendConversationMessage({
      target,
      message,
      conversationId: activeRef.current,
      onProgress,
      attachmentIds,
      action,
    })
    if (reply.conversation_id) activate(reply.conversation_id)
    void refreshList()
    return reply
  }
  /** Silinen konuşma açıksa yeni sohbete geçilir. */
  const forget = (id: string | null) => {
    if (id === null || activeRef.current === id) startNew()
  }
  /** Açık konuşmadaki bir cevaba geri bildirim (ADR-036); konuşma yoksa (henüz gönderilmemiş) hata. */
  const feedbackPath = (seq: number) => {
    if (!activeRef.current) throw new Error("conversation not saved")
    return `/conversations/${encodeURIComponent(activeRef.current)}/messages/${seq}/feedback`
  }
  const giveFeedback = async (seq: number, input: FeedbackInput) => {
    const saved = await api.put<MessageFeedback>(feedbackPath(seq), input)
    if (activeRef.current) void queryClient.invalidateQueries({ queryKey: conversationKeys.detail(activeRef.current) })
    return saved
  }
  const withdrawFeedback = async (seq: number) => {
    await api.delete<void>(feedbackPath(seq))
    if (activeRef.current) void queryClient.invalidateQueries({ queryKey: conversationKeys.detail(activeRef.current) })
  }

  return {
    list,
    activeId,
    chatKey,
    /** Seçili konuşmanın turları; yükleniyorsa undefined (sohbet beklesin), yeni sohbette boş. */
    initialTurns: selected === null ? [] : detail.data ? turnsOf(detail.data) : undefined,
    detail,
    open,
    startNew,
    send,
    forget,
    giveFeedback,
    withdrawFeedback,
  }
}

export function useDeleteConversation() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.delete<void>(`/conversations/${encodeURIComponent(id)}`),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["conversations"] }),
  })
}

export function useDeleteAllConversations() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => api.delete<{ deleted: number }>("/conversations"),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["conversations"] }),
  })
}
