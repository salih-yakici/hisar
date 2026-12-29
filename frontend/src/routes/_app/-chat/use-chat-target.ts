/** Sohbet ekranının hedefi: adresteki asistan, tanınmıyorsa varsayılan; ekranda açık olan sekmede hatırlanır (SSD). */
import { useEffect, useEffectEvent, useState } from "react"
import { useLocation } from "@tanstack/react-router"

import { GENERAL_VALUE, parseTarget } from "@/features/conversations/target"
import type { ChatSettings } from "@/features/conversations/types"
import { rememberSelection, type ChatSelection } from "@/lib/chat/last-selection"
import { useCollectionGone } from "@/lib/collections/hooks"
import { clearSession, useSessionOwner } from "@/lib/session-state"
import { STORAGE_KEYS } from "@/lib/storage"

export function useChatTarget(
  { assistant, conversation }: ChatSelection,
  settings: ChatSettings | undefined,
  /** Hatırlanan hedef artık yok: adres varsayılanın boş sohbetiyle değiştirilir */
  onGone: (next: ChatSelection) => void
) {
  const restored = useLocation({ select: (l) => l.state.restoredChat === true })
  const owner = useSessionOwner()
  const target = assistant === undefined ? undefined : parseTarget(assistant)
  // Koleksiyon yalnız hatırlamayla ve konuşmasız açılınca sorulur: konuşma duruyorsa koleksiyon kalksa da okunur;
  // konuşma da silinmişse adres önce konuşmasız olur (404), sonra buraya gelir
  const collection = useCollectionGone(
    restored && !conversation && target?.kind === "collection" ? target.id : undefined
  )
  const fallback = settings?.generalEnabled ? GENERAL_VALUE : settings?.assistants[0]?.id
  // Kapatılmış genel asistan ya da silinmiş asistan bağlantısı: varsayılana düş
  const known =
    target !== undefined &&
    (target.kind === "general"
      ? !!settings?.generalEnabled
      : target.kind === "collection"
        ? !collection.gone
        : !!settings?.assistants.some((a) => a.id === target.id))
  const value = assistant !== undefined && known ? assistant : (fallback ?? GENERAL_VALUE)
  // Liste gelmeden karar verilmez
  const ready = settings !== undefined && !collection.checking
  const unknown = ready && assistant !== undefined && !known
  // Boş ya da ilk cevabı süren sohbeti ekranda kurulu hedef: menüden yeniden Sohbet'e basınca liste beklenirken sökülmez
  const [opened, setOpened] = useState<string>()
  if (ready && !unknown && !conversation && opened !== assistant) setOpened(assistant)
  const leave = useEffectEvent(() => onGone(fallback ? { assistant: fallback } : {}))
  useEffect(() => {
    if (!ready || (!assistant && !conversation)) return
    if (!unknown) return rememberSelection(STORAGE_KEYS.chatLast, { assistant: value, conversation }, owner)
    clearSession(STORAGE_KEYS.chatLast, owner)
    if (restored) leave()
  }, [ready, assistant, unknown, value, conversation, owner, restored])
  return {
    value,
    /** Kurumda konuşulacak hiçbir hedef yok */
    empty: !fallback && !assistant,
    restored,
    /** Ekran açılırken hatırlanan hedef denetleniyor ya da adres değişiyor: eski konuşma okunmaz */
    settling: (collection.checking && opened !== assistant) || (restored && unknown),
  }
}
