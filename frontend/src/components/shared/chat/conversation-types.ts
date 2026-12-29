import type { ReactNode } from "react"
import type { AttachmentRef, FeedbackInput, MessageFeedback } from "@/lib/chat/api"
import type { ChatQueue, ChatReply, ChatStepRef } from "@/lib/chat/types"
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
/** Resim neden eklenemez (GR): hata kodu, mesajı `errors.ts`'ten. Önce hedefin görmesi, sonra kurum anahtarı. */
export type ChatImageBlock = "image_input_unsupported" | "image_input_not_allowed"
/** Sohbete dosya ekleme (ADR-038): yükleme ve kaldırma çağırandan; en çok `max` dosya. `images` (GR): verilmezse
 * resim türü seçicide yok, karar sunucuda; `allowed` → seçicide resim; kod → resim yüklenmez, çipte nedeni. */
export interface ChatAttachments {
  upload: (file: File) => Promise<AttachmentRef>
  remove: (id: string) => Promise<void>
  max: number
  images?: "allowed" | ChatImageBlock
}
/** Yazma alanının hazır prompt'ları (PPY): "+" menüsünde listelenir; `items` yüklenene kadar yok. */
export interface ChatPrompts {
  items: readonly { id: string; name: string; body: string }[] | undefined
  error: unknown
  onRetry: () => void
}
/** Yazma alanına dışarıdan metin koyma (proje sayfasındaki prompt listesi): yazılmış metni silmez, göndermez; odak
 * yazma alanına geçer. */
export interface ComposerHandle {
  insert: (text: string) => void
}
/** Çalışma paneli için son koşunun durumu (Playground): canlı adımlar ya da son cevabın adımları. */
export interface ChatActivity {
  pending: boolean
  failed: boolean
  /** Kullanıcı durdurdu: adımlar o ana kadar atılanlar, cevap yok */
  stopped?: boolean
  steps: ChatStepRef[]
  reply: ChatReply | null
  /** Koşu ya da kod çalıştırması sırada (ADR-087, CAK) */
  queued?: ChatQueue
}
/** Sesli konuşma (SES S6): ses kanalı açık, yayındaki asistanda ya da genel sohbette (GSA, kurum anahtarı `voice_call`).
 * Bilet çağırandan (`POST /voice/agent/sessions`);
 * `orb` kürenin ortası (asistanın avatarı), `note` görüşme altındaki bilgi. Görüşme sohbete yazılmaz. */
/** Sohbette sesli konuşma: görüşme bileti, isteğe bağlı küre ve not (SES S6). */
export type ChatVoice = {
  start: () => Promise<VoiceTicket>
  orb?: ReactNode
  note?: string
  /** Ortalanmış başlangıç ekranının başlığı, hedefin adıyla (Sohbet ekranı ve proje sayfası, GDS); Dene vermez */
  title?: string
  /** Sohbet ekranında yazdırma mikrofonunun yanında: dalga simgesi ve "Sesli görüşme başlat" (GSA) */
  call?: boolean
}
