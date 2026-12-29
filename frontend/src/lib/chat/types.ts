/** Portal sohbet yanıtının biçimi (portal-api ChatOut ile aynı; özellikler arası ortak tip). */
import type { components } from "@/lib/api-types.gen"
import { numberFormat } from "@/lib/format"
import { translate } from "@/lib/i18n"

type Schemas = components["schemas"]

/** Sohbet yanıtının parçaları: portal-api şemasından üretilen tipler (`npm run gen:api`, elle yazılmaz). */
export type ChatSourceRef = Schemas["ChatSourceOut"]
/** Araç adımı; `steps`: alt asistanın adımları, `pending`: yazma önerildi, onay bekliyor (ADR-040). */
export type ChatStepRef = Schemas["ChatStepOut"]
/** Görev koşusunun adımı: sohbet adımı + `running` (süren alt görev) ve `auto` (onaysız yazma, kademe 3). */
export type TaskStepRef = Schemas["TaskStepOut"]
/** Sandbox'ın teslim ettiği dosya (ADR-042): indirme /api/files/{id} */
export type ChatFileRef = Schemas["ChatFileOut"]
/** Onay kartı (ADR-040): asistanın yapmak istediği yazma işlemi. */
export type ChatPendingAction = Schemas["ChatPendingActionOut"]
/** Bir cevapta uygulanan karar. */
export type ChatActionResult = Schemas["ChatActionOut"]

/** Kullanıcının onay kartındaki kararı (sonraki sohbet turuyla gider). */
export interface ChatDecision {
  id: string
  /** OT O4: `edit` argümanı değiştirip onaylar, `respond` işlem yapmadan asistana not düşer */
  decision: "approve" | "reject" | "edit" | "respond"
  args?: Record<string, unknown>
  message?: string
}

export type ChatReply = Schemas["ChatOut"]

/** Sıradaki yer (ADR-087). `code`: kod çalıştırma sırası (CAK), koşu sürerken; değilse kurumun asistan kapısı. */
export interface ChatQueue {
  position: number
  code: boolean
}

/** Akışta gelen ara olay (arayüz katmanı; api-client olaylarından eşlenir). */
export type ChatProgress =
  | { kind: "delta"; text: string }
  | { kind: "step"; step: ChatStepRef }
  | ({ kind: "queued" } & ChatQueue) // `position` 0: sıra geldi
  | { kind: "status"; text: string } // araç başladı: kurumun bekleme ifadesinden durum satırı (göç 0096)

export interface ChatMessageIn {
  role: "user" | "assistant"
  content: string
}

/** Cevabın altındaki ölçü satırı: "3,2 sn · 912 girdi → 40 çıktı token"; bilinmeyen parça atlanır. */
export function replyMeta(r: ChatReply): string {
  const parts: string[] = []
  if (r.duration_ms) {
    parts.push(translate("{{n}} sn", { n: numberFormat({ maximumFractionDigits: 1 }).format(r.duration_ms / 1000) }))
  }
  if (r.usage) {
    const nf = numberFormat()
    parts.push(
      translate("{{input}} girdi → {{output}} çıktı token", {
        input: nf.format(r.usage.prompt_tokens),
        output: nf.format(r.usage.completion_tokens),
      })
    )
  }
  return parts.join(" · ")
}
