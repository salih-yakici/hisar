import type { ReactNode } from "react"
import type { AttachmentRef, FeedbackInput, MessageFeedback } from "@/lib/chat/api"
import type { ChatReply, ChatStepRef } from "@/lib/chat/types"
import type { VoiceTicket } from "@/lib/voice-call/transport"

/** Kayıtlı konuşmada cevaba geri bildirim (ADR-036); taslak denemede verilmez. */
export interface ChatFeedback {
  canShare: boolean
  give: (seq: number, input: FeedbackInput) => Promise<MessageFeedback>
  withdraw: (seq: number) => Promise<void>
}
/** Cevabı veren asistan (ADR-039): avatar + ad; verilmezse "Asistan" yazar. */
export interface ChatSpeaker {
  name: string
  avatar: ReactNode
}
/** Sohbete dosya ekleme (ADR-038): yükleme ve kaldırma çağırandan; en çok `max` dosya. */
export interface ChatAttachments {
  upload: (file: File) => Promise<AttachmentRef>
  remove: (id: string) => Promise<void>
  max: number
}
/** Çalışma paneli için son koşunun durumu (Playground): canlı adımlar ya da son cevabın adımları. */
export interface ChatActivity {
  pending: boolean
  failed: boolean
  /** Kullanıcı durdurdu: adımlar o ana kadar atılanlar, cevap yok */
  stopped?: boolean
  steps: ChatStepRef[]
  reply: ChatReply | null
  /** Kurumun kapısı dolu, koşu sırada: sıradaki yer (ADR-087) */
  queued?: number
}
/** Sesli konuşma (SES S6): yalnızca ses kanalı açık, yayındaki asistanda. Bilet çağırandan (`POST /voice/agent/sessions`);
 * `orb` kürenin ortası (asistanın avatarı), `note` görüşme altındaki bilgi. Görüşme sohbete yazılmaz. */
/** Sohbette sesli konuşma: görüşme bileti, isteğe bağlı küre ve not (SES S6). */
export type ChatVoice = { start: () => Promise<VoiceTicket>; orb?: ReactNode; note?: string }
