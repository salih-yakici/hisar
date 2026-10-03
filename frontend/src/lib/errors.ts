/**
 * Hata kodu → Türkçe mesaj. TEK yer (docs/10 tasarım kuralı 3, .claude/skills/portal-ekrani).
 * Mesaj neyin yanlış olduğunu değil, NE YAPILACAĞINI söyler (Vercel kontrol listesi).
 * docs/03'teki her kodun burada olduğunu errors.test.ts denetler.
 */
import { ApiError } from "@/lib/api-error"

export const ERROR_MESSAGES: Record<string, string> = {
  // oturum ve kimlik
  not_authenticated: "Oturumun sona erdi. Devam etmek için yeniden giriş yap.",
  csrf_required: "İstek doğrulanamadı. Sayfayı yenileyip tekrar dene.",
  invalid_login_state: "Giriş tamamlanamadı. Giriş sayfasından yeniden başla.",
  identity_unavailable: "Kimlik servisine şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene.",
  email_not_verified: "Önce e-posta adresini doğrula; gelen kutundaki bağlantıya tıkla.",
  // kiracı ve yetki
  no_tenant: "Hesabın henüz bir kuruma bağlı değil. Başvuru yapabilir ya da davet bekleyebilirsin.",
  tenant_not_active: "Kurum hesabı şu an etkin değil. Yöneticinle ya da destekle iletişime geç.",
  forbidden: "Bu işlem için yetkin yok. Kurum yöneticinden yetki iste.",
  not_found: "Aradığın kayıt bulunamadı. Silinmiş olabilir; listeyi yenile.",
  // kayıt
  already_member: "Hesabın zaten bir kuruma bağlı. Panele dönmek için yeniden giriş yap.",
  signup_pending: "Bekleyen bir başvurun var. Onaylanınca e-posta alacaksın.",
  slug_taken: "Bu kısa ad kullanılamıyor. Başka bir kısa ad dene.",
  // kullanıcılar
  user_exists: "Bu kişi zaten kurumda.",
  user_in_other_tenant: "Bu kişi başka bir kurumun üyesi; aynı anda tek kuruma üye olunabilir.",
  last_owner: "Kurumun son sahibi kaldırılamaz. Önce başka birine sahip rolü ver.",
  // anahtarlar
  key_name_taken: "Bu adla bir anahtar zaten var. Farklı bir ad seç.",
  key_limit_reached: "Anahtar sınırına ulaştın. Kullanmadığın bir anahtarı silip tekrar dene.",
  user_limit_reached: "Kurumun kullanıcı sınırına ulaştı. Ayrılan birini çıkar veya destekle iletişime geç.",
  idempotency_key_reused: "Bu istek farklı bilgilerle zaten gönderildi. Sayfayı yenileyip tekrar dene.",
  idempotency_in_progress: "Aynı istek hâlâ işleniyor. Birkaç saniye bekleyip listeyi yenile.",
  // genel
  validation_error: "Bazı alanlar geçersiz. İşaretli alanları düzeltip tekrar gönder.",
  rate_limited: "Çok fazla deneme yaptın. Biraz bekleyip tekrar dene.",
  gateway_unavailable: "Model servisine şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene.",
  // agent-service / API anahtarıyla gelen hatalar (portal göstermez ama kılavuzda geçer)
  missing_api_key: "İstekte API anahtarı yok. Authorization: Bearer <anahtar> başlığını ekle.",
  invalid_api_key: "API anahtarı geçersiz ya da silinmiş. Portaldan yeni bir anahtar oluştur.",
  key_not_bound_to_tenant: "Bu anahtar bir kuruma bağlı değil. Portaldan oluşturulan bir anahtar kullan.",
  assistant_not_found: "Asistan bulunamadı. Adını kontrol et ya da katalogdan bir asistan seç.",
  request_token_limit_exceeded: "İstenen yanıt uzunluğu kurum sınırını aşıyor. max_tokens değerini düşür.",
  quota_exceeded: "Bütçe ya da hız sınırına ulaşıldı. Sınır yenilenene kadar bekle ya da bütçeyi artır.",
  gateway_rejected: "İstek model servisi tarafından reddedildi. Model adını ve parametreleri kontrol et.",
  // yalnızca istemcide oluşanlar
  network_error: "Sunucuya ulaşılamadı. İnternet bağlantını kontrol edip tekrar dene.",
  service_unavailable: "Portal servisine şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene.",
  unexpected_error: "Beklenmeyen bir hata oluştu. Tekrar dene; sürerse destekle iletişime geç.",
  internal_error: "Beklenmeyen bir hata oluştu. Tekrar dene; sürerse istek kimliğiyle destekle iletişime geç.",
}

export function errorMessage(error: unknown): string {
  const code = error instanceof ApiError ? error.code : "unexpected_error"
  return ERROR_MESSAGES[code] ?? ERROR_MESSAGES.unexpected_error
}

/** Destek talebinde verilecek iz: kullanıcıya küçük yazıyla gösterilir. */
export function errorReference(error: unknown): string | null {
  return error instanceof ApiError ? error.requestId : null
}
