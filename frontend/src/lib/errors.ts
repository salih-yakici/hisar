/**
 * Hata kodu → mesaj (Türkçe anahtar, seçili dile çevrilir; ADR-023). TEK yer (docs/10 tasarım kuralı 3, .claude/agents/frontend-engineer.md).
 * Mesaj neyin yanlış olduğunu değil, NE YAPILACAĞINI söyler (Vercel kontrol listesi).
 * docs/03'teki her kodun burada olduğunu errors.test.ts denetler.
 */
import { ApiError } from "@/lib/api-error"
import { sideValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { ACCESS_ERRORS } from "@/lib/errors-access"
import { AGENT_API_ERRORS } from "@/lib/errors-agent-api"
import { CONNECTION_ERRORS } from "@/lib/errors-connections"
import { DOCGEN_DETAIL_MESSAGES, DOCGEN_ERRORS } from "@/lib/errors-docgen"
import { INSTRUCTIONS_BLOCKED, PROJECT_ERRORS } from "@/lib/errors-projects"
import { SANDBOX_DETAIL_MESSAGES, SANDBOX_ERRORS } from "@/lib/errors-sandbox"
import { SSO_ERRORS } from "@/lib/errors-sso"
import { VOICE_ERRORS, VOICE_PREVIEW_LIMIT } from "@/lib/errors-voice"
import { k, translate } from "@/lib/i18n"
import { type DetailMessage, readDetail } from "@/lib/error-details"
import { AVATAR_MAX_MB, AVATAR_MIN_SIDE } from "@/lib/avatar-limits"
import { CATEGORY } from "@/lib/guard-categories"
import { lookup } from "@/lib/lookup"

const ERROR_MESSAGES: Record<string, string> = {
  // oturum ve kimlik
  not_authenticated: k("Oturumun sona erdi. Devam etmek için yeniden giriş yap."),
  invalid_org_token: k("Oturumun sona erdi. Devam etmek için yeniden giriş yap."), // iç uç (SG F2); kullanıcıya oturum düşmüş gibi
  csrf_required: k("İstek doğrulanamadı. Sayfayı yenileyip tekrar dene."),
  invalid_login_state: k("Giriş tamamlanamadı. Giriş sayfasından yeniden başla."),
  identity_unavailable: k("Kimlik servisine şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene."),
  email_not_verified: k("Önce e-posta adresini doğrula; gelen kutundaki bağlantıya tıkla."),
  // operatör konsolu (ADR-029)
  operator_required: k("Bu hesap operatör değil. Operatör hesabıyla giriş yap ya da platform yöneticisine başvur."),
  operator_role_required: k("Rolün bu bölüme yetmiyor. Kurum ve kısıt işlemleri için platform operatörüne başvur."),
  mfa_required: k("İki aşamalı doğrulama gerekli. Yeniden giriş yap; bu kez doğrulama kodun sorulacak."),
  tenant_not_found: k("Kurum bulunamadı. Listeyi yenile; kısa ad değişmiş olabilir."),
  provisioning_in_progress: k("Başka bir onay işlemi sürüyor. Birkaç saniye sonra tekrar dene."),
  invalid_tenant_status: k("Kurumun durumu bu arada değişmiş. Listeyi yenileyip tekrar bak."),
  phone_number_taken: k("Bu telefon numarası başka bir kuruma atanmış. Numara listesine bakıp başka bir numara seç."),
  // kiracı ve yetki
  no_tenant: k("Hesabın henüz bir kuruma bağlı değil. Başvuru yapabilir ya da davet bekleyebilirsin."),
  tenant_not_active: k("Kurum hesabı şu an etkin değil. Yöneticinle ya da destekle iletişime geç."),
  forbidden: k("Bu işlem için yetkin yok. Kurum yöneticinden yetki iste."),
  not_found: k("Aradığın kayıt bulunamadı. Silinmiş olabilir; listeyi yenile."),
  // kayıt
  already_member: k("Hesabın zaten bir kuruma bağlı. Panele dönmek için yeniden giriş yap."),
  signup_pending: k("Bekleyen bir başvurun var. Onaylanınca e-posta alacaksın."),
  slug_taken: k("Bu kısa ad kullanılamıyor. Başka bir kısa ad dene."),
  // kullanıcılar
  user_exists: k("Bu kişi zaten kurumda."),
  user_in_other_tenant: k("Bu kişi başka bir kurumun üyesi; aynı anda tek kuruma üye olunabilir."),
  last_owner: k("Kurumun son sahibi kaldırılamaz. Önce başka birine sahip rolü ver."),
  // anahtarlar
  key_name_taken: k("Bu adla bir anahtar zaten var. Farklı bir ad seç."),
  key_limit_reached: k("Anahtar sınırına ulaştın. Kullanmadığın bir anahtarı silip tekrar dene."),
  // Doküman işleme sebepleri (documents.error, docs/03) — "işlenemedi" yetmez (docs/10)
  scanned_pdf: k("Taranmış PDF: dosyada metin katmanı yok. Metin içeren bir PDF yükle (OCR yakında)."),
  encrypted_document: k("Dosya parolalı veya şifreli. Parolasını kaldırıp tekrar yükle."),
  archive_too_large: k("Dosya açıldığında çok büyük (sıkıştırılmış içerik sınırı aşıyor). Dosyayı bölüp tekrar yükle."),
  empty_document: k("Dosyada okunabilir metin bulunamadı."),
  parse_failed: k("Dosya okunamadı; bozuk olabilir. Dosyayı yeniden kaydedip tekrar yükle."),
  chunk_limit_reached: k("Kurumunun doküman kapasitesi doldu. Eski dokümanları sil veya destekle iletişime geç."),
  processing_timeout: k("Doküman işlenirken zaman aşımı oldu. Tekrar yükle; sürerse destekle iletişime geç."),
  embedding_failed: k("Doküman işlenirken model yanıt vermedi. Tekrar yükle; sürerse destekle iletişime geç."),
  processing_failed: k("Doküman işlenirken beklenmeyen bir hata oluştu. Tekrar yükle; sürerse destekle iletişime geç."),
  collection_name_taken: k("Bu adla bir koleksiyon zaten var. Başka bir ad seç."),
  collection_limit_reached: k("Koleksiyon sınırına ulaştın. Kullanmadığın bir koleksiyonu silip tekrar dene."),
  document_limit_reached: k("Bu koleksiyonun doküman sınırı doldu. Eski dokümanları silip tekrar dene."),
  document_too_large: k("Dosya çok büyük. Sınırın altındaki bir dosya yükle."),
  ...VOICE_ERRORS,
  ...ACCESS_ERRORS,
  ...SANDBOX_ERRORS,
  ...CONNECTION_ERRORS,
  ...AGENT_API_ERRORS,
  ...SSO_ERRORS,
  ...DOCGEN_ERRORS,
  ...PROJECT_ERRORS,
  unsupported_document_type: k("Bu dosya türü desteklenmiyor. PDF, DOCX, XLSX, PPTX, HTML, MD veya TXT yükle."),
  document_conflict: k("Doküman aynı anda değişti. Birkaç saniye sonra tekrar dene."),
  storage_unavailable: k("Dosya deposuna şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene."),
  search_unavailable: k("Arama şu an çalışmıyor. Birkaç dakika sonra tekrar dene."),
  assistant_unavailable: k("Asistan şu an yanıt vermiyor. Birkaç dakika sonra tekrar dene."),
  assistant_limit_reached: k("Asistan sınırına ulaştın. Kullanmadığın bir asistanı silip tekrar dene."),
  // yaşam döngüsü (ADR-043)
  assistant_not_published: k("Bu asistan henüz yayınlanmadı. Dene ve yayınla adımından yayınla."),
  nothing_to_publish: k("Taslak yayındaki sürümle aynı. Önce bir değişiklik yap ve kaydet."),
  publish_rule_failed: k("Taslak kurumun yayın kuralını geçmedi. Değerlendirmeyi bu taslakla koşup tekrar dene."),
  // skill deposu (ADR-045)
  skill_slug_taken: k("Bu kısa ad kullanılıyor (kurumda ya da platformda). Başka bir kısa ad seç."),
  skill_limit_reached: k("Skill sınırına ulaştın. Kullanmadığın bir skill'i silip tekrar dene."),
  skill_too_large: k("Ek dosyalar çok fazla ya da çok büyük. Dosya sayısını veya boyutunu azalt."),
  skill_not_found: k("Skill bulunamadı. Silinmiş olabilir; listeyi yenile."),
  // sandbox (ADR-042)
  file_not_found: k("Dosya bulunamadı ya da indirme süresi doldu. Asistandan dosyayı yeniden üretmesini iste."),
  // çalıştırma API'si (ADR-046) — dış uygulamalar içindir; portalda görünürse anlamlı olsun
  run_not_found: k("Çalıştırma bulunamadı. Kimliği ve onu başlatan API anahtarını kontrol et."),
  run_not_waiting: k("Çalıştırma bu işlem için onay beklemiyor; durumu yeniden sorgula."),
  delegate_invalid: k("Alt asistan kurumunda yayınlanmış başka bir asistan olmalı."),
  delegate_cycle: k("Seçtiğin asistan zaten bu asistana soruyor; iki yönlü bağ kurulamaz."),
  environment_empty: k("Bu ortamda sürüm yok; önce teste yayınla."),
  webhook_limit_reached: k("Webhook adresi sınırına ulaştın; birini sil."),
  webhook_suspended: k("Adres askıda; önce etkinleştir."),
  empty_answer: k(
    "Asistan şu an cevap üretemedi. Biraz sonra tekrar dene; sürerse istek kimliğiyle destekle iletişime geç."
  ),
  // dört göz (ADR-052)
  four_eyes_needs_two_admins: k(
    "Dört göz için kurumda en az iki yönetici (owner/admin) olmalı. Önce bir yönetici davet et."
  ),
  four_eyes_self: k("Kendi isteğini onaylayamazsın; başka bir yönetici onaylamalı."),
  change_request_exists: k("Bu hedef için bekleyen bir onay isteği var. Önce o sonuçlansın ya da geri çek."),
  change_request_stale: k("Hedef istekten sonra değişti; istek geçersiz oldu. Güncel hâliyle yeniden gönder."),
  change_request_closed: k("Bu istek zaten sonuçlanmış. Listeyi yenile."),
  // kurum araç kuralları (ADR-049)
  tool_rule_invalid: k(
    "Kural geçersiz: aracın bağlantıda olduğunu, sayı koşullarına sayı girdiğini ve “Onay iste”yi yalnızca yazma aracında kullandığını kontrol et."
  ),
  tool_rule_limit_reached: k("Kural sınırına ulaştın. Kullanılmayan bir kuralı silip tekrar dene."),
  eval_case_limit_reached: k("Değerlendirme setinde soru sınırına ulaştın. Bazı soruları çıkarıp tekrar kaydet."),
  eval_set_empty: k("Değerlendirme seti boş. Önce soru ekleyip kaydet."),
  eval_run_active: k("Bu asistan için bir değerlendirme zaten sürüyor. Bitmesini bekle ya da durdur."),
  eval_run_limit_reached: k("Günlük değerlendirme sınırına ulaşıldı. Yarın tekrar dene ya da destekle iletişime geç."),
  eval_no_documents: k("Asistanın bağlı koleksiyonlarında hazır doküman yok. Önce doküman yükle ve asistana bağla."),
  eval_suggestion_failed: k("Soru önerisi üretilemedi. Biraz sonra tekrar dene."),
  unsupported_eval_file: k("Dosya okunamadı. Excel (.xlsx) ya da CSV yükle; şablonu indirip kullanabilirsin."),
  tool_limit_reached: k("Asistanın araç sınırına ulaştın. Birkaç aracı kaldır."),
  template_not_found: k("Bu şablon artık katalogda yok. Sayfayı yenileyip başka bir şablon seç."),
  collection_not_found: k(
    "Seçtiğin koleksiyonlardan biri bulunamadı; silinmiş olabilir. Listeyi yenileyip tekrar seç."
  ),
  content_blocked: k("İleti kurumunun güvenlik kurallarına takıldı. İçeriği değiştirip yeniden deneyebilirsin."),
  payload_too_large: k("İstek çok büyük. Daha kısa bir mesajla ya da daha küçük bir dosyayla tekrar dene."),
  embed_disabled: k("Bu asistan için gömme kapalı. Asistanın son adımındaki “Uygulamana göm” bölümünden aç."),
  embed_session_invalid: k("Gömme oturumunun süresi doldu. Sunucundan yeni bir belirteç al."),
  model_not_allowed: k("Bu anahtar yalnızca bağlı olduğu gömülü asistanı çağırabilir."),
  eval_candidate_closed: k("Bu aday zaten değerlendirildi. Listeyi yenile."),
  attachment_budget_full: k("Bu sohbetteki dosyalar sınıra ulaştı. Dosyayı yeni bir sohbette ekle."),
  avatar_invalid: k("Avatar geçersiz. PNG, JPEG ya da WebP; büyük ve kareye yakın bir görsel seç."),
  avatar_too_large: k("Görsel çok büyük. Daha küçük bir görsel yükle."),
  general_assistant_disabled: k("Genel asistan kurumunda kapalı. Listeden bir asistan seç."),
  general_attachments_disabled: k(
    "Genel sohbette dosya ekleme kurumunda kapalı. Eki kaldırıp gönder ya da kurum yöneticinden açmasını iste."
  ),
  // Sohbette resim (GR, GR-ekler §3; image_store_disabled public-api koşulu 1)
  image_input_unsupported: k("Bu asistan resim okuyamıyor. Resmi kaldır ya da resim okuyabilen bir asistan seç."),
  image_input_not_allowed: k(
    "Kurumunuzda sohbette resim kapalı. Kurum yöneticisi Ayarlar › Kurum bölümünden açabilir."
  ),
  image_store_disabled: k("Resim şu an kaydedilemiyor; biraz sonra tekrar dene."),
  eval_case_duplicate: k("Bu soru sette zaten var. Soruyu değiştir ya da adayı yoksay."),
  task_schedule_invalid: k("Zamanlama geçersiz ya da saatte birden sık. Hazır kalıplardan birini seç."),
  task_limit_reached: k("Kurumun görev sınırı doldu. Kullanmadığın bir görevi sil."),
  tasks_disabled: k("Otonom görevler bu kurumda kapalı."),
  task_paused: k("Görev durdurulmuş. Önce başlat, sonra çalıştır."),
  task_assistant_unpublished: k("Görev yalnızca yayındaki asistanla çalışır. Asistanı önce yayınla."),
  task_autonomy_gate: k("Kademe 3'ün şartları henüz tutmuyor. Görev ayrıntısındaki listeye bak."),
  template_update_none: k("Şablonun yeni sürümü yok ya da bildirim kapatıldı. Sayfayı yenile."),
  template_update_stale: k("Şablonun daha yeni bir sürümü yayımlandı. Farkı yeniden aç ve tekrar dene."),
  template_slug_taken: k("Bu kısa ad yerleşik katalogda var. YAML'da başka bir kısa ad (slug) seç."),
  template_unchanged: k("Taslak yayındaki sürümle aynı. Önce taslağı değiştir, sonra yayımla."),
  template_not_published: k("Bu işlem yalnızca yayındaki şablonda yapılır. Önce şablonu yayımla."),
  template_audience_invalid: k(
    "Hedef geçersiz. Seçili kurumlara yayımda en az bir var olan kurum seç; herkese yayımda kurum seçme."
  ),
  template_invalid: k(
    "Şablon katalog kurallarına uymuyor (kısa ad, talimat, araçlar ya da skill'ler). Ayrıntıya göre düzeltip yeniden yükle."
  ),
  template_export_invalid: k(
    "Bu asistan şablon olarak dışa aktarılamıyor (kısa adı ya da tanımı katalog kurallarına uymuyor). Kısa adı ve ayarları kontrol et."
  ),
  task_result_email_disabled: k(
    "Görev sonucunu e-postayla gönderme kurumunda kapalı. Kurum sahibi Görev ayarları › E-posta'dan açabilir."
  ),
  task_autonomy_request: k("Bu kademe yalnızca onay isteğiyle açılır. Görev ayrıntısından “Onaya gönder”i kullan."),
  task_trigger_rejected: k("Görev tetiği reddedildi. İmzayı ya da adresi görev ayarlarından yenile."),
  assistant_archived: k("Bu asistan arşivde. Konuşmayı okuyabilirsin; yeni soru için asistan arşivden çıkarılmalı."),
  assistant_busy: k("Asistanın süren işi var. Bitmesini bekle ya da koşuları iptal edip arşivle."),
  assistant_not_archived: k("Kalıcı silme yalnızca arşivdeki asistanda. Önce arşivle."),
  assistant_delete_blocked: k("Asistan hâlâ kullanılıyor. Görevlerini ve onu alt asistan olarak kullananları kaldır."),
  collection_archived: k("Koleksiyon arşivde. Kullanmak için önce arşivden çıkar."),
  collection_busy: k("Koleksiyonda işlenen doküman var. İşlem bitince tekrar dene."),
  collection_not_archived: k("Kalıcı silme yalnızca arşivdeki koleksiyonda. Önce arşivle."),
  collection_delete_blocked: k("Koleksiyonda işlenen doküman var. İşlem bitince kalıcı silebilirsin."),
  document_in_trash: k("Bu adla bir doküman Silinenler'de. Önce geri al ya da kalıcı sil."),
  guardrail_rule_limit_reached: k("Kural sınırına ulaştın. Kullanmadığın bir kuralı silip tekrar dene."),
  // koruma profilleri (KS)
  guard_profile_not_found: k("Koruma profili bulunamadı. Silinmiş olabilir; listeyi yenile."),
  guard_profile_name_taken: k("Bu adla bir koruma profili zaten var. Başka bir ad seç."),
  guard_profile_limit_reached: k("Koruma profili sınırına ulaştın. Kullanmadığın bir profili silip tekrar dene."),
  guard_default_profile_locked: k("Varsayılan koruma profili silinemez. Kurallarını düzenleyebilirsin."),
  guard_topic_limit_reached: k("Yasak konu sınırına ulaştın. Gereksiz bir konuyu çıkarıp tekrar kaydet."),
  guard_profile_in_use: k("Bu profili asistanlar kullanıyor. Önce asistanlarda başka bir profil seç, sonra sil."),
  guard_text_too_long: k("Denetlenecek metin çok uzun. Metni kısaltıp tekrar dene."),
  guard_model_not_available: k(
    "Koruma modeli olarak yalnızca açık bir sohbet modeli seçilebilir. Listeden bir model seç ya da kapalı bırak."
  ),
  guard_service_unavailable: k("Koruma servisine şu an ulaşılamıyor. Biraz sonra tekrar dene."),
  guard_semantic_required: k("Kurum tabanı bu asistanda anlamsal denetim istiyor; anahtar kapatılamaz."),
  agent_busy: k("Kurumunda şu an çok sayıda asistan çalışıyor. Biraz bekleyip tekrar dene."),
  four_eyes_waiting: k("Bu işlem ikinci onay bekliyor. Başka bir yönetici onaylayınca çalıştırabilirsin."),
  four_eyes_no_edit: k("İkinci onay isteyen işlem düzenlenemez. Vazgeç ve asistandan düzeltilmiş hâlini iste."),
  user_budget_exceeded: k(
    "Bu ayki kullanım sınırın doldu. Yeni ay başında açılır; acilse kurum yöneticinden sınırı artırmasını iste."
  ),
  queue_unavailable: k("Arka plan kuyruğuna şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene."),
  queue_disabled: k("Bu arka plan işi bu kurulumda kapalı. Açılması için operatöre başvur."),
  user_limit_reached: k("Kurumun kullanıcı sınırına ulaştı. Ayrılan birini çıkar veya destekle iletişime geç."),
  idempotency_key_reused: k("Bu istek farklı bilgilerle zaten gönderildi. Sayfayı yenileyip tekrar dene."),
  idempotency_in_progress: k("Aynı istek hâlâ işleniyor. Birkaç saniye bekleyip listeyi yenile."),
  // H11, H13 ve servis hataları (portal ve sohbet adımlarında görünür)
  assistant_conflict: k("Aynı anda aynı adla bir asistan oluşturuldu. Sayfayı yenileyip tekrar dene."),
  capacity_full: k("Platform kapasitesi şu an dolu. Kapasite açılınca onay verilebilir."),
  embedding_unavailable: k("Arama şu an yapılamıyor. Birkaç dakika sonra tekrar dene."),
  // genel
  validation_error: k("Bazı alanlar geçersiz. İşaretli alanları düzeltip tekrar gönder."),
  rate_limited: k("Çok fazla deneme yaptın. Biraz bekleyip tekrar dene."),
  assistant_access_removed: k(
    "Bu asistana erişimin yok; eski konuşmaları okuyabilirsin ama yeni ileti gönderemezsin. Erişim için kurum yöneticine yaz."
  ),
  key_create_limit: k(
    "Günlük API anahtarı oluşturma sınırını aştın. Sayaç, ilk anahtardan 24 saat sonra sıfırlanır; daha fazlası gerekiyorsa destek ekibinden sınırı artırmasını iste."
  ),
  gateway_unavailable: k("Model servisine şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene."),
  limit_not_tenant_scoped: k(
    "Bu kısıt platform genelinde; kurum bazında değiştirilemez (limits.toml, kod incelemesiyle)."
  ),
  limit_increase_too_large: k(
    "Tek seferde en çok iki katına çıkarılabilir. Daha küçük bir değer gir; gerekirse sonra tekrar artır."
  ),
  limit_above_model_context: k("Değer modelin bağlam sınırından büyük olamaz. Daha küçük bir değer gir."),
  limit_not_overridden: k("Bu kurumda kısıt zaten varsayılan değerde."),
  limit_reason_required: k("Gerekçe yaz; değişiklik denetim kaydına geçer."),
  limit_invalid_value: k("Değer sıfır ya da daha büyük olmalı."),
  // yalnızca istemcide oluşanlar
  network_error: k("Sunucuya ulaşılamadı. İnternet bağlantını kontrol edip tekrar dene."),
  service_unavailable: k("Portal servisine şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene."),
  unexpected_error: k("Beklenmeyen bir hata oluştu. Tekrar dene; sürerse destekle iletişime geç."),
  internal_error: k("Beklenmeyen bir hata oluştu. Tekrar dene; sürerse istek kimliğiyle destekle iletişime geç."),
}

/** Koddan mesaj (ör. doküman hata kodu `documents.error`); bilinmeyen kod genel mesaj. */
export function messageForCode(code: string): string {
  return translate(ERROR_MESSAGES[code] ?? ERROR_MESSAGES.unexpected_error)
}

/** Koruma kuralının etiketi (ADR-031): katalogdaki kurallar okunur adla; kurumun kendi kalıbı kendi adıyla;
 * kelime listesi yalnızca "gizli ifade" — kelimenin kendisi hiçbir zaman gelmez. */
const PERSONAL_DATA: Record<string, string> = {
  TCKN: k("TC kimlik numarası"),
  VKN: k("vergi kimlik numarası"),
  IBAN: k("IBAN"),
  TELEFON: k("telefon numarası"),
  EPOSTA: k("e-posta adresi"),
  KART: k("kart numarası"),
  PLAKA: k("araç plakası"),
  IP: k("IP adresi"),
}
const WORD_RULE = "word"
const WORD_LIST = k("kurumun gizli ifade listesi")
// Eski anlamsal koruyucunun (AK) etiketleri: geçmiş koşu özetlerinde kalır
const LEGACY_SEMANTIC: Record<string, string> = {
  GUARD_TEHDIT: k("tehdit içeriği"),
  GUARD_NEFRET: k("nefret söylemi"),
  GUARD_NEFRET_AYRIMCILIK: k("nefret ya da ayrımcılık içeriği"),
}
/** Koruma Servisi etiketleri (KS): `GUARD_<KATEGORİ>` ve yasak konu. */
const GUARD_PREFIX = "GUARD_"
const TOPIC_RULE = "GUARD_TOPIC"

/** Kuralın okunur adı (koşu özeti ve engel iletisi); bilinmeyen `GUARD_` etiketi ham gösterilmez. */
export function guardRuleLabel(rule: string): string {
  const name = lookup(PERSONAL_DATA, rule) ?? lookup(LEGACY_SEMANTIC, rule)
  if (name) return translate(name)
  if (rule === WORD_RULE) return translate(WORD_LIST)
  if (!rule.startsWith(GUARD_PREFIX)) return rule
  if (rule === TOPIC_RULE) return translate("Kurumunun yasakladığı bir konu")
  const category = lookup(CATEGORY, rule.slice(GUARD_PREFIX.length).toLowerCase())
  return category ? translate(category) : translate("Kurumunun bir güvenlik kuralı")
}

/** Engel iletisindeki "Neden: …" ifadesi (KSD): kişisel veri türü, gizli ifade, kurum kalıbının adı ya da kural adı. */
function guardReason(rule: string): string {
  const entity = lookup(PERSONAL_DATA, rule)
  if (entity) return translate("Kişisel veri ({{name}})", { name: translate(entity) })
  if (rule === WORD_RULE) return translate("Kurumunun gizli ifade listesindeki bir ifade")
  if (!rule.startsWith(GUARD_PREFIX)) return translate('Kurumunun "{{rule}}" kuralı', { rule })
  return guardRuleLabel(rule)
}

/** Engelin tarafına göre ileti (KSD, K3): neden iletinin içinde, son cümle kuralları kimin belirlediğini söyler. */
const BLOCKED = enumMap(sideValues)<{ reason: string; plain: string }>({
  input: {
    reason: k(
      "Mesajın güvenlik kurallarına takıldı ve asistana gönderilmedi. Neden: {{reason}}. Mesajını düzenleyip yeniden gönderebilirsin. Bu kuralları kurumunun yöneticileri belirler."
    ),
    plain: k(
      "Mesajın güvenlik kurallarına takıldı ve asistana gönderilmedi. Mesajını düzenleyip yeniden gönderebilirsin. Bu kuralları kurumunun yöneticileri belirler."
    ),
  },
  output: {
    reason: k(
      "Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Neden: {{reason}}. Sorunu farklı biçimde sormayı deneyebilirsin. Bu kuralları kurumunun yöneticileri belirler."
    ),
    plain: k(
      "Asistanın cevabı güvenlik kurallarına takıldı ve gösterilmedi. Sorunu farklı biçimde sormayı deneyebilirsin. Bu kuralları kurumunun yöneticileri belirler."
    ),
  },
})

function blockedMessage(side: string | undefined, rule: string | undefined): string | null {
  const reason = rule ? guardReason(rule) : null
  const texts = lookup(BLOCKED, side)
  if (texts) return reason ? translate(texts.reason, { reason }) : translate(texts.plain)
  // Taraf bilinmiyor (eski sunucu): nedeni söyler; neden de yoksa kodun düz iletisi
  return reason
    ? translate(
        "İleti güvenlik kurallarına takıldı. Neden: {{reason}}. Bu kuralları kurumunun yöneticileri belirler.",
        {
          reason,
        }
      )
    : null
}

/** Kurumun ret metni (KYR, ADR-104 Ek 6): sunucu `{field: "message", issue: "tenant"}` ile işaretlediyse ileti
 * kurumun yöneticisinin yazdığı metindir, sonuna kuralları kimin belirlediği eklenir. İşaretsiz sunucu iletisi hiçbir
 * kodda gösterilmez (ham ileti kuralı). */
const TENANT_MESSAGE = "tenant"

function tenantRefusal(detail: (field: string) => string | undefined, error: ApiError): string | null {
  const message = error.serverMessage?.trim()
  if (detail("message") !== TENANT_MESSAGE || !message) return null
  return translate("{{message}} Bu kuralları kurumunun yöneticileri belirler.", { message })
}

/** Kullanıcının mesajı girdi denetiminde engellendi mi (KSD): kayıtsız sohbet turu düşürür. */
export function isInputBlock(error: unknown): boolean {
  return error instanceof ApiError && error.code === "content_blocked" && readDetail(error)("side") === "input"
}

/** Proje talimatının koruma engeli (KPA): talimata özgü ileti; kurumun ret metni önce. */
function instructionsBlocked(detail: (field: string) => string | undefined, error: ApiError): string {
  const rule = detail("rule")
  const own = rule
    ? translate(INSTRUCTIONS_BLOCKED.reason, { reason: guardReason(rule) })
    : translate(INSTRUCTIONS_BLOCKED.plain)
  return tenantRefusal(detail, error) ?? own
}

/** Ayrıntıdan ileti kuran kodlar: çekirdek kayıtlar + alan dosyalarının kayıtları (tek kayıt defteri). */
const DETAIL_MESSAGES: Record<string, DetailMessage> = {
  key_create_limit: (detail) => {
    const limit = detail("limit")
    return limit
      ? translate(
          "Günlük API anahtarı oluşturma sınırını ({{limit}} anahtar) aştın. Sayaç, ilk anahtardan 24 saat sonra sıfırlanır; daha fazlası gerekiyorsa destek ekibinden sınırı artırmasını iste.",
          { limit }
        )
      : null
  },
  content_blocked: (detail, error) => tenantRefusal(detail, error) ?? blockedMessage(detail("side"), detail("rule")),
  // Şablon kataloğu (SK, operatör konsolu): kuralın nedeni operatörün kendi girdisine dair, iletiye eklenir
  template_invalid: templateReason("template_invalid"),
  template_audience_invalid: templateReason("template_audience_invalid"),
  guard_profile_in_use: (detail) => {
    const count = detail("assistants")
    return count
      ? translate("Bu profili {{count}} asistan kullanıyor. Önce o asistanlarda başka bir profil seç, sonra sil.", {
          count,
        })
      : null
  },
  avatar_too_large: () => translate("Görsel çok büyük. En fazla {{max}} MB yükle.", { max: AVATAR_MAX_MB }),
  avatar_invalid: () =>
    translate("Avatar geçersiz. PNG, JPEG ya da WebP; en az {{min}}×{{min}}, kareye yakın bir görsel seç.", {
      min: AVATAR_MIN_SIDE,
    }),
  ...SANDBOX_DETAIL_MESSAGES,
  ...DOCGEN_DETAIL_MESSAGES,
}

function templateReason(code: string): DetailMessage {
  return (detail) => {
    const reason = detail("reason")
    return reason ? translate("{{message}} Neden: {{reason}}", { message: messageForCode(code), reason }) : null
  }
}

/** `subject`: hatanın düştüğü alan; "instructions" koruma engelinde talimat metni, "voice_preview" ("Dinle") sınır. */
export function errorMessage(error: unknown, subject?: "instructions" | "voice_preview"): string {
  if (!(error instanceof ApiError)) return messageForCode("unexpected_error")
  if (subject === "instructions" && error.code === "content_blocked")
    return instructionsBlocked(readDetail(error), error)
  if (subject === "voice_preview" && error.code === "rate_limited") return translate(VOICE_PREVIEW_LIMIT)
  return DETAIL_MESSAGES[error.code]?.(readDetail(error), error) ?? messageForCode(error.code)
}

/** Destek talebinde verilecek iz: kullanıcıya küçük yazıyla gösterilir. */
export function errorReference(error: unknown): string | null {
  return error instanceof ApiError ? error.requestId : null
}
