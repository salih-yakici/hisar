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
  // Doküman işleme sebepleri (documents.error, docs/03) — "işlenemedi" yetmez (docs/10)
  scanned_pdf: "Taranmış PDF: dosyada metin katmanı yok. Metin içeren bir PDF yükle (OCR yakında).",
  encrypted_document: "Dosya parolalı veya şifreli. Parolasını kaldırıp tekrar yükle.",
  empty_document: "Dosyada okunabilir metin bulunamadı.",
  parse_failed: "Dosya okunamadı; bozuk olabilir. Dosyayı yeniden kaydedip tekrar yükle.",
  chunk_limit_reached: "Kurumunun doküman kapasitesi doldu. Eski dokümanları sil veya destekle iletişime geç.",
  processing_timeout: "Doküman işlenirken zaman aşımı oldu. Tekrar yükle; sürerse destekle iletişime geç.",
  embedding_failed: "Doküman işlenirken model yanıt vermedi. Tekrar yükle; sürerse destekle iletişime geç.",
  collection_name_taken: "Bu adla bir koleksiyon zaten var. Başka bir ad seç.",
  collection_limit_reached: "Koleksiyon sınırına ulaştın. Kullanmadığın bir koleksiyonu silip tekrar dene.",
  document_limit_reached: "Bu koleksiyonun doküman sınırı doldu. Eski dokümanları silip tekrar dene.",
  document_too_large: "Dosya çok büyük. Sınırın altındaki bir dosya yükle.",
  unsupported_document_type: "Bu dosya türü desteklenmiyor. PDF, DOCX, XLSX, PPTX, HTML, MD veya TXT yükle.",
  document_conflict: "Doküman aynı anda değişti. Birkaç saniye sonra tekrar dene.",
  storage_unavailable: "Dosya deposuna şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene.",
  search_unavailable: "Arama şu an çalışmıyor. Birkaç dakika sonra tekrar dene.",
  assistant_unavailable: "Asistan şu an yanıt vermiyor. Birkaç dakika sonra tekrar dene.",
  assistant_limit_reached: "Asistan sınırına ulaştın. Kullanmadığın bir asistanı silip tekrar dene.",
  tool_limit_reached: "Bir asistana en fazla 6 araç verilebilir. Birkaç aracı kaldır.",
  template_not_found: "Bu şablon artık katalogda yok. Sayfayı yenileyip başka bir şablon seç.",
  collection_not_found: "Seçtiğin koleksiyonlardan biri bulunamadı; silinmiş olabilir. Listeyi yenileyip tekrar seç.",
  content_blocked:
    "Mesajın kurumun koruma kurallarına takıldı: kişisel veri ya da gizli bir ifade içeriyor. Bu bilgiyi çıkarıp tekrar dene.",
  payload_too_large: "Mesaj çok uzun. Sohbeti yenileyip daha kısa bir mesajla tekrar dene.",
  embed_disabled: "Bu asistan için gömme kapalı. Asistanın son adımındaki “Uygulamana göm” bölümünden aç.",
  embed_session_invalid: "Gömme oturumunun süresi doldu. Sunucundan yeni bir belirteç al.",
  model_not_allowed: "Bu anahtar yalnızca bağlı olduğu gömülü asistanı çağırabilir.",
  mcp_url_not_public:
    "MCP adresi genel internetten erişilebilir bir https adresi olmalı (iç ağ adresleri kullanılamaz).",
  mcp_url_unresolvable: "MCP adresinin alan adı çözülemedi. Adresi kontrol et.",
  mcp_not_connectable: "Bu bağlantı henüz desteklenmiyor.",
  mcp_connection_exists: "Bu adla bir bağlantı zaten var. Başka bir ad seç.",
  mcp_connection_limit_reached: "MCP bağlantı sınırına ulaştın. Kullanmadığın bir bağlantıyı sil.",
  mcp_write_tool_blocked: "Yazma yapabilen araçlar açılamaz; yalnızca okuma araçlarını seç.",
  mcp_not_approved: "Bağlantı henüz onaylanmadı. Onaydan sonra araçları seçebilirsin.",
  mcp_unreachable: "MCP sunucusuna ulaşılamadı. Adresi ve belirteci kontrol et.",
  mcp_already_reviewed: "Bağlantı zaten değerlendirilmiş.",
  guardrail_unavailable: "Koruma kuralları model geçidine uygulanamadı. Değişikliklerin kaydedilmedi; tekrar dene.",
  guardrail_conflict: "Kurumunun model geçidi kaydı doğrulanamadı. Destek ekibine bildir.",
  guardrail_rule_limit_reached: "Kural sınırına ulaştın. Kullanmadığın bir kuralı silip tekrar dene.",
  agent_busy: "Kurumunda şu an çok sayıda asistan çalışıyor. Biraz bekleyip tekrar dene.",
  queue_unavailable: "İndeksleme kuyruğuna şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene.",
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

/** Koddan Türkçe mesaj (ör. doküman hata kodu `documents.error`); bilinmeyen kod genel mesaj. */
export function messageForCode(code: string): string {
  return ERROR_MESSAGES[code] ?? ERROR_MESSAGES.unexpected_error
}

export function errorMessage(error: unknown): string {
  const code = error instanceof ApiError ? error.code : "unexpected_error"
  return ERROR_MESSAGES[code] ?? ERROR_MESSAGES.unexpected_error
}

/** Destek talebinde verilecek iz: kullanıcıya küçük yazıyla gösterilir. */
export function errorReference(error: unknown): string | null {
  return error instanceof ApiError ? error.requestId : null
}
