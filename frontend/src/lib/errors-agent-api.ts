/** agent-service ve API anahtarıyla gelen hatalar (portal göstermez ama kılavuzda geçer): `errors.ts`'deki tek
 * tabloya katılır (ERROR_MESSAGES). */
import { k } from "@/lib/i18n"

export const AGENT_API_ERRORS: Record<string, string> = {
  missing_api_key: k("İstekte API anahtarı yok. Authorization: Bearer <anahtar> başlığını ekle."),
  invalid_api_key: k("API anahtarı geçersiz ya da silinmiş. Portaldan yeni bir anahtar oluştur."),
  key_not_bound_to_tenant: k("Bu anahtar bir kuruma bağlı değil. Portaldan oluşturulan bir anahtar kullan."),
  assistant_not_found: k("Asistan bulunamadı. Adını kontrol et ya da katalogdan bir asistan seç."),
  thread_exists: k("Bu kimlikle bir thread zaten var. Yeni bir kimlik kullan ya da mevcut thread'i aç."),
  thread_limit_reached: k(
    "Anahtar başına thread sınırına ulaşıldı. Eski thread'leri sil ya da yöneticinden sınırı artırmasını iste."
  ),
  thread_busy: k("Bu thread'de süren bir koşu var. Bitmesini bekle ya da koşuyu sıraya al."),
  thread_interrupted: k("Thread onay bekliyor. Önce bekleyen işlemi onayla ya da reddet."),
  thread_not_interrupted: k("Thread onay beklemiyor; durumunu yeniden sorgula."),
  run_active: k("Süren koşu silinemez. Önce iptal et, sonra sil."),
  webhook_not_registered: k(
    "Webhook adresi kurumun kayıtlı ve etkin adreslerinden biri olmalı. Adresi portalda Webhook'lar sayfasından ekle."
  ),
  installation_exists: k("Bu kısa adla kurulu bir ajan var. Başka bir kısa ad seç."),
  installation_needs_config: k(
    "Kurulu ajanın yapılandırması artık geçersiz. Yönetici Ajanlar sayfasında değerleri yeniden kaydetmeli."
  ),
  installation_limit_reached: k(
    "Kurumun kurulu ajan sınırına ulaşıldı. Kullanmadığın bir kurulumu kaldır ya da yöneticinden sınırı artırmasını iste."
  ),
  package_version_exists: k("Paketin içeriği değişti; yayımlamak için sürüm numarasını artır."),
  background_run_limit: k(
    "Kurumun arka plan koşusu sınırı dolu. Biri bitince yeniden dene ya da yöneticinden sınırı artırmasını iste."
  ),
  config_invalid: k("Ajan ayarlarından bazıları geçersiz. İşaretli alanları düzeltip yeniden kaydet."),
  request_token_limit_exceeded: k("İstenen yanıt uzunluğu kurum sınırını aşıyor. max_tokens değerini düşür."),
  budget_exceeded: k("Kurumun aylık bütçesi doldu; ayın 1'inde yenilenir. Bütçeyi artırmak için yöneticinle görüş."),
  quota_exceeded: k("Bütçe ya da hız sınırına ulaşıldı. Sınır yenilenene kadar bekle ya da bütçeyi artır."),
  gateway_rejected: k("İstek model servisi tarafından reddedildi. Model adını ve parametreleri kontrol et."),
  chat_model_not_allowed: k(
    "Kurumunun bu modele erişimi yok ya da anahtar engellenmiş. Operatörden model iznini güncellemesini iste."
  ),
  context_too_long: k(
    "Konuşma ya da okunan dokümanlar modelin sınırını aşıyor. Yeni bir sohbet başlat ya da soruyu daraltıp tekrar dene."
  ),
  model_retired: k("Bu model kullanımdan kaldırıldı. Hata ayrıntısındaki yerine geçen modelin adını istekte kullan."),
  model_disabled: k("Bu model geçici olarak kapalı. Bir süre sonra yeniden dene ya da başka bir model seç."),
  model_timeout: k("Model zamanında yanıt vermedi. Soruyu kısaltıp tekrar dene; sürerse destekle iletişime geç."),
  conversation_full: k("Bu sohbet çok uzadı. Yeni sohbet başlat; önceki sohbet geçmişte kalır."),
}
