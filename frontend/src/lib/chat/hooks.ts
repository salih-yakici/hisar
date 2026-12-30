/** Konuşma hook'ları (React Query): bileşenler veriyi bunlarla alır (F1 K1 a). */
import { useEffect, useRef, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { api } from "@/lib/api-client"
import type { ChatDecision, ChatProgress } from "@/lib/chat/types"
import {
  conversationKeys,
  myConversationsQueryOptions,
  myUsageQueryOptions,
  requestSecondApproval,
  secondApprovalQueryOptions,
  conversationsQueryOptions,
  conversationQueryOptions,
  messageStepsQueryOptions,
  sendConversationMessage,
  toolLabelsQueryOptions,
  turnsOf,
} from "@/lib/chat/api"
import type { MessageFeedback, FeedbackInput, ConversationTarget, StoredStepsRef } from "@/lib/chat/api"
import { POLL } from "@/lib/query-timing"
import type { components } from "@/lib/api-types.gen"

/** Koşu bitince (`pending` false olunca) yeniden okunur: uyarı güncel kalır. */
export function useMyUsage(pending: boolean) {
  const queryClient = useQueryClient()
  const usage = useQuery(myUsageQueryOptions)
  const was = useRef(pending)
  useEffect(() => {
    if (was.current && !pending) void queryClient.invalidateQueries({ queryKey: myUsageQueryOptions.queryKey })
    was.current = pending
  }, [pending, queryClient])
  return usage.data
}

export function useMyConversations() {
  return useQuery(myConversationsQueryOptions)
}

/** Ekrandaki sohbetin kaydı: geçmiş listesinden; liste sınırının dışındaysa sohbet ekranının zaten okuduğu ayrıntıdan
 * (`useConversationChat`; burada yeni istek atılmaz). */
export function useOpenConversation(id: string | null) {
  const history = useMyConversations()
  const detail = useQuery({ ...conversationQueryOptions(id ?? ""), enabled: false })
  if (id === null) return undefined
  return history.data?.find((c) => c.id === id) ?? (history.data ? detail.data?.conversation : undefined)
}

const FIRST_CHAT = "new-0"
const newChatKey = () => `new-${Date.now()}`

/**
 * Bir hedefin (asistan / koleksiyon) konuşmalı sohbet durumu: liste, seçili konuşma, yeni sohbet, gönderme.
 * `chatKey` yalnızca kullanıcı başka konuşma açınca ya da yeni sohbet başlatınca değişir (sohbet bileşeni
 * yeniden kurulur); gönderimle açılan konuşmada (`adopt`) değişmez — ekrandaki turlar korunur. `send` konuşmayı
 * kendisi etkin yapmaz: cevap gelene kadar ekran başka sohbete geçmiş olabilir; kimliği koşunun ekranı alır
 * (`ChatConversation` › `onConversation`). `asked`: ekran kullanıcının seçimiyle açıldı (dönüş değil), konuşma yoksa
 * yeni sohbet istenmiş sayılır.
 */
export function useConversationChat(target: ConversationTarget, initialId: string | null = null, asked = false) {
  const queryClient = useQueryClient()
  const list = useQuery(conversationsQueryOptions(target))
  const [selected, setSelected] = useState<string | null>(initialId)
  const [chatKey, setChatKey] = useState(() => (initialId ? `c-${initialId}` : asked ? newChatKey() : FIRST_CHAT))
  const activeRef = useRef<string | null>(initialId)
  const [activeId, setActiveId] = useState<string | null>(initialId)
  const detail = useQuery({ ...conversationQueryOptions(selected ?? ""), enabled: selected !== null })
  // Turlar yalnızca sohbet kurulurken okunur: önbellek geçersizse (cevap geldi, kayıt daha yeniden okunmadı) taze kayıt
  // beklenir; kurulmuş sohbet arka plandaki okumada sökülmez
  const [shownKey, setShownKey] = useState<string | null>(null)
  // (`isInvalidated` sorgu sonucunda yok, değişince çizdirmez: taze kayıt aynıysa da bitişi `isFetching` haber verir)
  const current =
    selected === null ||
    (detail.isSuccess &&
      (!detail.isFetching || !queryClient.getQueryState(conversationQueryOptions(selected).queryKey)?.isInvalidated))
  if (current && shownKey !== chatKey) setShownKey(chatKey)
  const shown = current || shownKey === chatKey

  // Hedefin listesi ve Sohbet ekranının bütün konuşmalar listesi birlikte tazelenir
  const refreshList = () => queryClient.invalidateQueries({ queryKey: conversationKeys.root })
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
    setChatKey(newChatKey())
  }
  const send = async (
    message: string,
    onProgress?: (p: ChatProgress) => void,
    attachmentIds: string[] = [],
    action?: ChatDecision,
    signal?: AbortSignal
  ) => {
    const reply = await sendConversationMessage({
      target,
      message,
      conversationId: activeRef.current,
      onProgress,
      attachmentIds,
      action,
      signal,
    })
    void refreshList()
    // Açık konuşmanın saklanan turları da eskidi: çıkıp dönünce son soru ve cevap eksik açılmasın
    if (reply.conversation_id)
      void queryClient.invalidateQueries({ queryKey: conversationKeys.detail(reply.conversation_id) })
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
    /** Kullanıcı yeni sohbet istediyse isteğin kimliği (sayfaya dönüşte yok) */
    fresh: selected === null && chatKey !== FIRST_CHAT ? chatKey : undefined,
    /** Seçili konuşmanın turları; yükleniyorsa undefined (sohbet beklesin), yeni sohbette boş. */
    initialTurns: selected === null ? [] : shown && detail.data ? turnsOf(detail.data) : undefined,
    detail,
    open,
    startNew,
    adopt: activate,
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
    onSettled: () => queryClient.invalidateQueries({ queryKey: conversationKeys.root }),
  })
}

export function useDeleteAllConversations() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: () => api.delete<components["schemas"]["ConversationsDeletedOut"]>("/conversations"),
    onSettled: () => queryClient.invalidateQueries({ queryKey: conversationKeys.root }),
  })
}

/** Kayıtlı cevabın adımları; bileşen satır açılınca kurulur. */
export const useMessageSteps = (stored: StoredStepsRef) => useQuery(messageStepsQueryOptions(stored))

/** Araçların okunur adları (kabukta bir kez): adım ve onay kartı katalogdaki adla görünür. */
export const useToolLabels = () => useQuery(toolLabelsQueryOptions)

/** İkinci onay durumu (KK-B): beklerken 10 sn'de bir yenilenir (başka yönetici Onay istekleri'nden karar verir). */
export function useSecondApproval(actionId: string, enabled: boolean) {
  return useQuery({
    ...secondApprovalQueryOptions(actionId),
    enabled,
    refetchInterval: (q) => (q.state.data?.state === "pending" ? POLL.slow : false),
  })
}

export function useRequestSecondApproval() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: requestSecondApproval,
    onSuccess: (data, vars) => queryClient.setQueryData(secondApprovalQueryOptions(vars.actionId).queryKey, data),
  })
}
