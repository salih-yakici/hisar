/**
 * Portal konuşma geçmişi (ADR-032): asistan ve koleksiyon sohbetleri sunucuda saklanır, yalnızca sahibi görür.
 * Özellikler arası ortak (asistanlar + koleksiyonlar) olduğu için lib'te; bileşenler veriyi bu hook'larla alır.
 */
import { useRef, useState } from "react"
import { queryOptions, useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { components } from "@/lib/api-types.gen"
import type { ChatProgress, ChatReply, ChatSourceRef } from "@/lib/chat"
import { streamChat } from "@/lib/chat-stream"

export type Conversation = components["schemas"]["ConversationOut"]
export type ConversationDetail = components["schemas"]["ConversationDetailOut"]
export type MessageFeedback = components["schemas"]["FeedbackOut"]
export type FeedbackInput = components["schemas"]["FeedbackIn"]
export type ConversationTarget = { kind: "assistant" | "collection"; id: string }

/** Sohbet ekranındaki bir tur (ChatConversation ile aynı biçim). Kayıtlı cevapta sıra ve kullanıcının kendi
 * geri bildirimi de gelir (ADR-036). */
export type ChatTurn =
  | { role: "user"; content: string }
  | { role: "assistant"; content: string; result: ChatReply; feedback?: MessageFeedback | null }

const targetQuery = (t: ConversationTarget) =>
  t.kind === "assistant" ? `assistant_id=${encodeURIComponent(t.id)}` : `collection_id=${encodeURIComponent(t.id)}`
const chatPath = (t: ConversationTarget) =>
  t.kind === "assistant"
    ? `/assistants/${encodeURIComponent(t.id)}/chat`
    : `/collections/${encodeURIComponent(t.id)}/chat`

export const conversationKeys = {
  list: (t: ConversationTarget) => ["conversations", t.kind, t.id] as const,
  detail: (id: string) => ["conversation", id] as const,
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

/** Yeni soru: geçmiş sunucudan; `conversationId` yoksa yeni konuşma açılır (yanıtta kimliği gelir). */
export function sendConversationMessage({
  target,
  message,
  conversationId,
  onProgress,
}: {
  target: ConversationTarget
  message: string
  conversationId: string | null
  onProgress?: (p: ChatProgress) => void
}): Promise<ChatReply> {
  const body = { message, ...(conversationId ? { conversation_id: conversationId } : {}) }
  const path = chatPath(target)
  return onProgress ? streamChat(`${path}/stream`, body, onProgress) : api.post<ChatReply>(path, body)
}

/** Saklanan iletiler → sohbet turları (kaynaklar atıflarla yeniden bağlanır; adımlar saklanmaz). */
export function turnsOf(detail: ConversationDetail): ChatTurn[] {
  return detail.messages.map((m) =>
    m.role === "user"
      ? { role: "user", content: m.content }
      : {
          role: "assistant",
          content: m.content,
          result: { answer: m.content, sources: m.sources as ChatSourceRef[], steps: [], message_seq: m.seq },
          feedback: m.feedback ?? null,
        }
  )
}

/**
 * Bir hedefin (asistan / koleksiyon) konuşmalı sohbet durumu: liste, seçili konuşma, yeni sohbet, gönderme.
 * `chatKey` yalnızca kullanıcı başka konuşma açınca ya da yeni sohbet başlatınca değişir (sohbet bileşeni
 * yeniden kurulur); gönderimle açılan konuşmada değişmez — ekrandaki turlar korunur.
 */
export function useConversationChat(target: ConversationTarget) {
  const queryClient = useQueryClient()
  const list = useQuery(conversationsQueryOptions(target))
  const [selected, setSelected] = useState<string | null>(null)
  const [chatKey, setChatKey] = useState("yeni-0")
  const activeRef = useRef<string | null>(null)
  const [activeId, setActiveId] = useState<string | null>(null)
  const detail = useQuery({ ...conversationQueryOptions(selected ?? ""), enabled: selected !== null })

  const refreshList = () => queryClient.invalidateQueries({ queryKey: conversationKeys.list(target) })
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
  const send = async (message: string, onProgress?: (p: ChatProgress) => void) => {
    const reply = await sendConversationMessage({ target, message, conversationId: activeRef.current, onProgress })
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

export function useDeleteConversation(target: ConversationTarget) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.delete<void>(`/conversations/${encodeURIComponent(id)}`),
    onSettled: () => queryClient.invalidateQueries({ queryKey: conversationKeys.list(target) }),
  })
}

export function useDeleteAllConversations() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => api.delete<{ deleted: number }>("/conversations"),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["conversations"] }),
  })
}
