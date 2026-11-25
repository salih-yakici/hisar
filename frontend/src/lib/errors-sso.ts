/** Kurum SSO'sunun hata kodları (ADR-034): `errors.ts`'deki tek tabloya katılır (ERROR_MESSAGES). */
import { k } from "@/lib/i18n"

export const SSO_ERRORS: Record<string, string> = {
  sso_public_domain: k("Herkese açık e-posta alanı (gmail.com vb.) kullanılamaz. Kurumunun kendi alan adını gir."),
  sso_url_not_public: k(
    "Meta veri adresi genel internetten erişilebilir bir https adresi olmalı. Sağlayıcının yayımladığı adresi gir."
  ),
  sso_domain_taken: k("Bu alan adı başka bir kurumda kayıtlı. Doğru alan adını gir ya da destekle iletişime geç."),
  sso_dns_not_found: k(
    "DNS kaydı henüz görünmüyor. Kaydı eklediysen yayılması birkaç dakika sürebilir; biraz sonra yeniden doğrula."
  ),
  sso_domain_unverified: k("Önce alan adını DNS kaydıyla doğrula, sonra onaya gönder."),
  sso_already_submitted: k("İstek zaten onayda. Operatör inceleyince burada sonucu görürsün."),
  sso_not_configured: k("Önce bağlantı bilgilerini kaydet."),
  sso_not_live: k("SSO henüz etkin değil. Onaylandıktan sonra açıp kapatabilirsin."),
  sso_live: k(
    "Etkin SSO bağlantısı buradan silinmez. Kapatabilir ya da kaldırma için destekle iletişime geçebilirsin."
  ),
  sso_metadata_unreadable: k(
    "Sağlayıcının meta veri adresi okunamadı. Adresi ve sağlayıcının dışarıdan erişime açık olduğunu kontrol et."
  ),
  sso_not_submitted: k("Onay bekleyen SSO isteği yok. Listeyi yenile."),
  sso_changed: k("Kurum isteği inceleme sırasında değiştirdi. Listeyi yenileyip yeniden incele."),
}
