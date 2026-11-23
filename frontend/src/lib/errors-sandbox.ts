/** Kod çalıştırma ortamı (sandbox) ve tarayıcının hata kodları: `errors.ts`'deki tek tabloya katılır (ERROR_MESSAGES). */
import type { DetailMessage } from "@/lib/error-details"
import { k, translate } from "@/lib/i18n"

export const SANDBOX_ERRORS: Record<string, string> = {
  // ağ izin listesi (ADR-053)
  sandbox_domain_invalid: k(
    "Alan adı geçersiz. Yalnızca alan adı yaz (ör. api.firma.com.tr ya da *.firma.com.tr); IP, port, yol ve iç ağ adları eklenemez."
  ),
  sandbox_domain_exists: k("Bu alan adı listede zaten var."),
  sandbox_domain_limit_reached: k("İzin listesi sınırı doldu. Kullanılmayan bir alan adını kaldır."),
  // kod çalıştırma ve tarayıcı (sohbet adımlarında görünür; TA, ADR-078)
  sandbox_busy: k("Kod çalıştırma şu an meşgul. Biraz bekleyip tekrar dene."),
  browser_not_configured: k(
    "Tarayıcı açılamadı. Kurumun izin verdiği alan adı yoksa Ayarlar › Güvenlik › İnternet erişimi listesine ekle; varsa sandbox sınırını yükseltmesi için yöneticine başvur."
  ),
  browser_disabled: k("Tarayıcı bu kurulumda kapalı. Açılması için operatöre başvur."),
  browser_unavailable: k("Tarayıcıya şu an ulaşılamıyor. Biraz bekleyip tekrar dene."),
  sandbox_file_not_found: k("Dosya bulunamadı. Kodu yeniden çalıştırıp dosyayı tekrar üret."),
  sandbox_file_too_large: k("Dosya izin verilen boyutu aşıyor. Daha küçük bir dosyayla tekrar dene."),
  sandbox_session_not_found: k("Kod çalıştırma oturumunun süresi doldu. Soruyu yeniden sor."),
  sandbox_unavailable: k("Kod çalıştırma ortamına şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene."),
  sandbox_write_failed: k("Dosya yazılamadı; çalışma alanı dolu olabilir. Daha küçük bir dosyayla tekrar dene."),
}

/** İzin listesi sınırı (IE): toplam uzunluk ya da sayı (listedeki ve eklenmek istenen). */
export const SANDBOX_DETAIL_MESSAGES = {
  sandbox_domain_limit_reached: (detail) => {
    if (detail("reason") === "size")
      return translate(
        "İzin listesi çok uzun: alan adlarının toplam uzunluğu sınırı aşıyor. Uzun adlar yerine joker kullan (*.firma.com.tr) ya da kullanılmayanları kaldır."
      )
    const [limit, current, adding] = [detail("limit"), detail("current"), detail("adding")]
    return limit && current && adding
      ? translate(
          "İzin listesi sınırı {{limit}} alan adı; listede {{current}} var, {{adding}} yeni alan adı eklenmek istendi. Hiçbiri eklenmedi: listeyi kısalt ya da kullanılmayanları kaldır.",
          { limit, current, adding }
        )
      : null
  },
} satisfies Record<string, DetailMessage>
