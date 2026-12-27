/**
 * Yazmadan sonra gelen sohbet hatası (CY2 Y8). Sunucu `details` içinde yazmanın sonucunu söyler
 * (`{field: "write", issue}`): işlem yapıldı ya da cevapsız kaldı. Aynı isteği yinelemek ikinci kez yazabilir;
 * hata iletisi bu durumda yeniden deneme önermez.
 */
import { ApiError } from "@/lib/api-error"
import { readDetail } from "@/lib/error-details"
import { k, translate } from "@/lib/i18n"
import { lookup } from "@/lib/lookup"

const NOTES = {
  done: k("İşlem yapıldı, sonrasında bir sorun oluştu. Aynı işlemi yeniden isteme."),
  no_reply: k(
    "Zaman aşımı: sistemden cevap gelmedi, işlem yapılmış olabilir. Yeniden istemeden önce sistemde kontrol et."
  ),
}

/** `ERROR_MESSAGES`'taki iletinin yeniden deneme önermeyen hâli; sohbette yazmadan sonra gelebilen kodlar. */
const MESSAGES = {
  assistant_unavailable: k("Asistan şu an yanıt vermiyor."),
  content_blocked: k("İleti güvenlik kurallarına takıldı."),
  context_too_long: k("Konuşma ya da okunan dokümanlar modelin sınırını aşıyor."),
  model_timeout: k("Model zamanında yanıt vermedi."),
  rate_limited: k("Çok fazla deneme yaptın."),
}

/** Yazmadan sonra engellenen cevap (KDT): neyin engellendiğini söyler, yeniden sormayı önermez. Girdi engelinde ve
 * tarafı bilinmeyen engelde ileti tarafsız kalır. */
export const BLOCKED_AFTER_WRITE: Record<string, { reason: string; plain: string }> = {
  output: {
    reason: k(
      "Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Neden: {{reason}}. Bu kuralları kurumunun yöneticileri belirler."
    ),
    plain: k(
      "Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Bu kuralları kurumunun yöneticileri belirler."
    ),
  },
}

/** Hatanın altındaki satır; yazma yoksa ya da değer tanınmıyorsa null (değer ekrana basılmaz). */
export function writeNote(error: unknown): string | null {
  const note = error instanceof ApiError ? lookup(NOTES, readDetail(error)("write")) : undefined
  return note ? translate(note) : null
}

export function messageAfterWrite(error: ApiError): string | null {
  const message = writeNote(error) ? lookup(MESSAGES, error.code) : undefined
  return message ? translate(message) : null
}
