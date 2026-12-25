/** Bağlantıların hata kodları (MCP, REST API, adres denetimi): `errors.ts`'deki tek tabloya katılır (ERROR_MESSAGES). */
import { k } from "@/lib/i18n"

export const CONNECTION_ERRORS: Record<string, string> = {
  // REST API bağlantısı (ADR-051)
  api_spec_invalid: k(
    "API tanımı okunamadı ya da geçersiz. OpenAPI 3 / Swagger 2 belgesini ve uç açıklamalarını kontrol et."
  ),
  api_spec_fetch_failed: k(
    "OpenAPI adresine ulaşılamadı. Adresin https olduğunu ve dışarıdan erişilebildiğini kontrol et; olmuyorsa dosyayı yükle."
  ),
  api_operation_limit_reached: k("Bu bağlantı için işlem sınırını aştın. Gereken işlemleri seçip tekrar dene."),
  api_call_invalid: k("Bu işlem burada denenemez; yalnızca okuma işlemleri denenebilir ve girdi şemaya uymalı."),
  api_bridge_unavailable: k(
    "REST API köprüsüne şu an ulaşılamıyor. Biraz sonra tekrar dene; sürerse destekle iletişime geç."
  ),
  api_bridge_disabled: k("REST API bağlantıları bu kurulumda kapalı. Açılması için operatöre başvur."),
  // adres denetimi ve MCP bağlantıları (ADR-024, ADR-072)
  url_not_public: k("Adres genel internetten erişilebilir bir https adresi olmalı (iç ağ adresleri kullanılamaz)."),
  url_unresolvable: k("Adresin alan adı çözülemedi. Adresi kontrol et."),
  mcp_not_connectable: k("Bu bağlantı henüz desteklenmiyor."),
  mcp_connection_exists: k("Bu adla bir bağlantı zaten var. Başka bir ad seç."),
  mcp_connection_limit_reached: k("MCP bağlantı sınırına ulaştın. Kullanmadığın bir bağlantıyı sil."),
  mcp_write_tool_blocked: k("Yazma yapan araçlar okuma listesinde açılamaz; onaylı yazma olarak aç."),
  mcp_auth_failed: k("Bağlı sistem kimlik bilgisini reddetti. Bağlantıda “Kimlik bilgisi”ni güncelle."),
  mcp_server_rejected: k("Model geçidi bağlantı kaydını kabul etmedi. Adresi kontrol edip yeniden dene."),
  secret_store_unavailable: k("Bağlantı sırrı bu kurulumda saklanamıyor. Sistem yöneticisine bildir."),
  mcp_user_auth_required: k("Bu bağlantı için önce kendi hesabını bağla."),
  mcp_identity_mode_mismatch: k(
    "Bu işlem bağlantının kimlik türüne uymuyor. Kurum hesabıyla çalışan bağlantıda kişisel hesap bağlanmaz; REST API bağlantısının kimliği kendi ekranından değişir."
  ),
  mcp_oauth_unsupported: k(
    "Bu sistem kullanıcı başına girişi desteklemiyor. OAuth istemci bilgisini elle gir ya da kurum hesabıyla bağla."
  ),
  mcp_oauth_registration_failed: k(
    "Sistem otomatik istemci kaydını kabul etmedi. OAuth istemci kimliğini ve sırrını elle gir."
  ),
  mcp_oauth_exchange_failed: k("Bağlı sistem girişi tamamlamadı. Yeniden dene."),
  mcp_oauth_state_invalid: k("Hesap bağlama isteğinin süresi doldu. Yeniden bağla."),
  mcp_oauth_denied: k("Bağlı sistemde giriş onaylanmadı. Hesabı bağlamak için yeniden dene."),
  mcp_destructive_tool_blocked: k("Silme gibi geri alınamaz işlem yapan araçlar açılamaz."),
  mcp_action_not_found: k("Onay bekleyen işlem bulunamadı."),
  mcp_action_expired: k("Araç değişti ya da onayın süresi doldu; asistandan yeniden iste."),
  mcp_action_decided: k("Bu işlem için zaten karar verildi."),
  mcp_not_approved: k("Bağlantı henüz onaylanmadı. Onaydan sonra araçları seçebilirsin."),
  mcp_unreachable: k("MCP sunucusuna ulaşılamadı. Adresi ve belirteci kontrol et."),
  mcp_already_reviewed: k("Bağlantı zaten değerlendirilmiş."),
  // REST API çağrısı (H11, H13)
  api_secret_unreadable: k("Bağlantının kimlik bilgisi okunamadı. Bağlantıyı açıp kimlik bilgisini yeniden kaydet."),
  api_timeout: k("Bağlı API zamanında yanıt vermedi. Biraz sonra tekrar dene; sürerse API sahibine haber ver."),
  api_unreachable: k("Bağlı API'ye ulaşılamadı. Adresi ve API'nin açık olduğunu kontrol et."),
  // eski adlar (DZ4 adım 3, docs/03 › Dış sözleşme değişiklikleri): bir sürüm eşanlamlı, sonra silinir
  mcp_url_not_public: k("Adres genel internetten erişilebilir bir https adresi olmalı (iç ağ adresleri kullanılamaz)."),
  mcp_url_unresolvable: k("Adresin alan adı çözülemedi. Adresi kontrol et."),
}
