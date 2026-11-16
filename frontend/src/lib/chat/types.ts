/** Portal sohbet yanıtının biçimi (portal-api ChatOut ile aynı; özellikler arası ortak tip). */
import { numberFormat } from "@/lib/format"
import { translate } from "@/lib/i18n"

export interface ChatSourceRef {
  n: number
  document_id: string
  filename: string
  heading_path: string[]
  page_from: number | null
}

export interface ChatStepRef {
  tool: string
  arguments: Record<string, unknown>
  ok: boolean
  /** Başarısızsa nedeni (ADR-031): unreachable | tool_error | timeout | failed | rejected | auth_required */
  error?: string | null
  /** Yazma aracı önerildi, kullanıcı onayı bekliyor (ADR-040) */
  pending?: boolean
  /** Bağlı sistemin hata metni (yalnızca portal sohbetinde) */
  message?: string | null
  /** Araç sonucunda tanınan kayıt sayısı */
  count?: number | null
  /** Araç boş sonuç döndü */
  empty?: boolean
  /** Kuru çalıştırma: yazma dış sisteme gitmedi (önizleme, değerlendirme) */
  dry_run?: boolean
  /** Araç sonucu ya da kod çıktısı (kısaltılmış; yalnızca portal, ADR-042) */
  output?: string | null
  /** Alt asistanın adımları (ADR-047; `assistant:<ad>` adımında) */
  steps?: ChatStepRef[]
  /** `auth_required`: kullanıcının kendi hesabını bağlaması gereken bağlantının kısa adı (ADR-072) */
  link?: string | null
  /** Aracın çalışma süresi (yalnızca portal; adım ayrıntısı) */
  duration_ms?: number | null
  /** Bağlı sistemin katalog kartı ve sunucunun araç adı (okunur ad: lib/tool-labels) */
  catalog?: string | null
  title?: string | null
}

/** Sandbox'ın teslim ettiği dosya (ADR-042): indirme /api/files/{id} */
export interface ChatFileRef {
  id: string
  name: string
  size: number
  content_type: string
}

/** Onay kartı (ADR-040): asistanın yapmak istediği yazma işlemi. */
export interface ChatPendingAction {
  id: string
  connection: string
  tool: string
  arguments: Record<string, unknown>
  expires_at: string
  /** Öneriyi yapan alt asistan zinciri (ADR-054), üstten alta kısa adlar */
  via?: string[]
  /** Katalog kartı ve sunucunun araç adı (kartın okunur adı: lib/tool-labels) */
  catalog?: string | null
  title?: string | null
  /** Kurum kuralı ikinci onay istedi (KK-B): kart "İkinci onaya gönder" akışına geçer */
  four_eyes?: boolean
}

/** Bir cevapta uygulanan karar. */
export interface ChatActionResult {
  id: string
  status: "approved" | "rejected" | "failed"
}

/** Kullanıcının onay kartındaki kararı (sonraki sohbet turuyla gider). */
export interface ChatDecision {
  id: string
  /** OT O4: `edit` argümanı değiştirip onaylar, `respond` işlem yapmadan asistana not düşer */
  decision: "approve" | "reject" | "edit" | "respond"
  args?: Record<string, unknown>
  message?: string
}

/** Dayanak bulunamadı: aranan koleksiyonlar (kullanıcının zaten erişebildikleri). */
export interface ChatNotFound {
  reason: "no_match" | "no_collections" | string
  collections: string[]
}

export interface ChatReply {
  answer: string
  sources: ChatSourceRef[]
  steps: ChatStepRef[]
  /** Model token kullanımı ve uçtan uca süre (playground'da gösterilir) */
  usage?: { prompt_tokens: number; completion_tokens: number } | null
  duration_ms?: number
  not_found?: ChatNotFound | null
  /** Portal konuşma geçmişine yazıldıysa (ADR-032) */
  conversation_id?: string | null
  /** Kaydedilen cevabın konuşmadaki sırası: geri bildirim bununla verilir (ADR-036) */
  message_seq?: number | null
  /** Onay bekleyen yazma işlemi (ADR-040) */
  pending_action?: ChatPendingAction | null
  /** Bu cevapta uygulanan karar */
  action?: ChatActionResult | null
  /** Kod çalıştırmasının teslim ettiği dosyalar (ADR-042) */
  files?: ChatFileRef[]
}

/** Akışta gelen ara olay (arayüz katmanı; api-client olaylarından eşlenir). */
export type ChatProgress =
  | { kind: "delta"; text: string }
  | { kind: "step"; step: ChatStepRef }
  | { kind: "queued"; position: number } // kurumun kapısı dolu: sıradaki yer (ADR-087)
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
