/** Sohbet tipleri için test yapıcıları: üretilmiş şemanın varsayılanlı alanları (sunucu her yanıtta yazar) burada. */
import type { ChatPendingAction, ChatReply, ChatStepRef } from "@/lib/chat/types"

export const chatStep = (p: Partial<ChatStepRef> & Pick<ChatStepRef, "tool">): ChatStepRef => ({
  arguments: {},
  ok: true,
  dry_run: false,
  empty: false,
  pending: false,
  ...p,
})

export const pendingAction = (
  p: Omit<ChatPendingAction, "four_eyes"> & { four_eyes?: boolean }
): ChatPendingAction => ({
  four_eyes: false,
  ...p,
})

export const chatReply = (p: Partial<ChatReply> = {}): ChatReply => ({
  answer: "",
  duration_ms: 0,
  sources: [],
  steps: [],
  ...p,
})
