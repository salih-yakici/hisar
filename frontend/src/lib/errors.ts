/**
 * Hata kodu → mesaj (Türkçe anahtar, seçili dile çevrilir; ADR-023). TEK yer (docs/10 tasarım kuralı 3, .claude/skills/portal-screen).
 * Mesaj neyin yanlış olduğunu değil, NE YAPILACAĞINI söyler (Vercel kontrol listesi).
 * docs/03'teki her kodun burada olduğunu errors.test.ts denetler.
 */
import { ApiError } from "@/lib/api-error"
import { k, translate } from "@/lib/i18n"

export const ERROR_MESSAGES: Record<string, string> = {
  // oturum ve kimlik
  not_authenticated: k("Oturumun sona erdi. Devam etmek için yeniden giriş yap."),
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
  audio_too_large: k("Ses dosyası çok büyük. Kaydı bölüp parça parça gönder."),
  text_too_long: k("Metin çok uzun. Metni parçalara bölüp ayrı ayrı seslendir."),
  unknown_voice: k("Bu ses bulunamadı. Ses listesinden bir ses seç."),
  speech_unavailable: k("Ses hizmeti bu kurulumda kapalı. Operatörden ses modellerini açmasını iste."),
  lexicon_entry_exists: k("Bu yazılış sözlükte zaten var. Var olan kaydı düzenle."),
  lexicon_limit_reached: k("Sözlük dolu. Kullanılmayan kayıtları silip tekrar ekle."),
  voice_exists: k("Bu adla bir ses zaten var. Başka bir ad seç."),
  voice_limit_reached: k("Kurumun ses sınırı doldu. Kullanılmayan bir sesi geri çekip tekrar dene."),
  invalid_voice_state: k("Ses bu durumda bu işleme açık değil. Sayfayı yenileyip durumu kontrol et."),
  four_eyes_required: k("Sesi oluşturan kişi onaylayamaz. Başka bir yöneticiden onay iste."),
  voice_unavailable: k("Bu ses şu an kullanıma kapalı (onay bekliyor, askıda ya da geri çekildi). Başka bir ses seç."),
  voice_engine_unavailable: k("Ses modeline şu an ulaşılamıyor. Biraz sonra tekrar dene."),
  consent_link_invalid: k("Bağlantı geçersiz ya da süresi dolmuş. Kurumundan yeni bir bağlantı iste."),
  phrase_not_verified: k("Önce doğrulama cümlesini sesli oku."),
  voice_sample_invalid: k("Kayıt uygun değil. Süreye dikkat ederek yeniden kaydet."),
  voice_model_not_allowed: k("Kurumunun bu ses modeline erişimi yok. Operatörden model iznini güncellemesini iste."),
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
  // Sandbox ağ izin listesi (ADR-053)
  sandbox_domain_invalid: k(
    "Alan adı geçersiz. Yalnızca alan adı yaz (ör. api.firma.com.tr ya da *.firma.com.tr); IP, port, yol ve iç ağ adları eklenemez."
  ),
  sandbox_domain_exists: k("Bu alan adı listede zaten var."),
  sandbox_domain_limit_reached: k("İzin listesi sınırı doldu. Kullanılmayan bir alan adını kaldır."),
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
  tool_limit_reached: k("Bir asistana en fazla 6 araç verilebilir. Birkaç aracı kaldır."),
  template_not_found: k("Bu şablon artık katalogda yok. Sayfayı yenileyip başka bir şablon seç."),
  collection_not_found: k(
    "Seçtiğin koleksiyonlardan biri bulunamadı; silinmiş olabilir. Listeyi yenileyip tekrar seç."
  ),
  content_blocked: k(
    "Mesajın kurumun koruma kurallarına takıldı: kişisel veri ya da gizli bir ifade içeriyor. Bu bilgiyi çıkarıp tekrar dene."
  ),
  payload_too_large: k("Mesaj çok uzun. Sohbeti yenileyip daha kısa bir mesajla tekrar dene."),
  embed_disabled: k("Bu asistan için gömme kapalı. Asistanın son adımındaki “Uygulamana göm” bölümünden aç."),
  embed_session_invalid: k("Gömme oturumunun süresi doldu. Sunucundan yeni bir belirteç al."),
  model_not_allowed: k("Bu anahtar yalnızca bağlı olduğu gömülü asistanı çağırabilir."),
  eval_candidate_closed: k("Bu aday zaten değerlendirildi. Listeyi yenile."),
  attachment_budget_full: k("Bu sohbetteki dosyalar sınıra ulaştı. Dosyayı yeni bir sohbette ekle."),
  avatar_invalid: k("Avatar geçersiz. PNG, JPEG ya da WebP; en az 256×256, kareye yakın bir görsel seç."),
  avatar_too_large: k("Görsel çok büyük. En fazla 1 MB yükle."),
  general_assistant_disabled: k("Genel asistan kurumunda kapalı. Listeden bir asistan seç."),
  eval_case_duplicate: k("Bu soru sette zaten var. Soruyu değiştir ya da adayı yoksay."),
  // kurum SSO'su (ADR-034)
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
  identity_conflict: k(
    "Kimlik servisinde kayıt çakıştı. Keycloak'ta kurumun organizasyonunu kontrol edip tekrar dene."
  ),
  mcp_url_not_public: k(
    "MCP adresi genel internetten erişilebilir bir https adresi olmalı (iç ağ adresleri kullanılamaz)."
  ),
  mcp_url_unresolvable: k("MCP adresinin alan adı çözülemedi. Adresi kontrol et."),
  mcp_not_connectable: k("Bu bağlantı henüz desteklenmiyor."),
  mcp_connection_exists: k("Bu adla bir bağlantı zaten var. Başka bir ad seç."),
  mcp_connection_limit_reached: k("MCP bağlantı sınırına ulaştın. Kullanmadığın bir bağlantıyı sil."),
  mcp_write_tool_blocked: k("Yazma yapan araçlar okuma listesinde açılamaz; onaylı yazma olarak aç."),
  mcp_auth_failed: k("Bağlı sistem kimlik bilgisini reddetti. Bağlantıda “Kimlik bilgisi”ni güncelle."),
  mcp_user_auth_required: k("Bu bağlantı için önce kendi hesabını bağla."),
  mcp_oauth_unsupported: k(
    "Bu sistem kullanıcı başına girişi desteklemiyor. OAuth istemci bilgisini elle gir ya da kurum hesabıyla bağla."
  ),
  mcp_oauth_registration_failed: k(
    "Sistem otomatik istemci kaydını kabul etmedi. OAuth istemci kimliğini ve sırrını elle gir."
  ),
  mcp_oauth_exchange_failed: k("Bağlı sistem girişi tamamlamadı. Yeniden dene."),
  mcp_oauth_state_invalid: k("Hesap bağlama isteğinin süresi doldu. Yeniden bağla."),
  mcp_oauth_denied: k("Bağlı sistemde giriş onaylanmadı. Hesabı bağlamak için yeniden dene."),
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
  mcp_destructive_tool_blocked: k("Silme gibi geri alınamaz işlem yapan araçlar açılamaz."),
  mcp_action_not_found: k("Onay bekleyen işlem bulunamadı."),
  mcp_action_expired: k("İşlemin onay süresi doldu; asistandan yeniden iste."),
  mcp_action_decided: k("Bu işlem için zaten karar verildi."),
  mcp_not_approved: k("Bağlantı henüz onaylanmadı. Onaydan sonra araçları seçebilirsin."),
  mcp_unreachable: k("MCP sunucusuna ulaşılamadı. Adresi ve belirteci kontrol et."),
  mcp_already_reviewed: k("Bağlantı zaten değerlendirilmiş."),
  guardrail_unavailable: k("Koruma kuralları model geçidine uygulanamadı. Değişikliklerin kaydedilmedi; tekrar dene."),
  guardrail_not_loaded: k(
    "Koruma kuralları model geçidinde etkinleşmedi; değişikliklerin kaydedilmedi. Destek ekibine bildir."
  ),
  guardrail_conflict: k("Kurumunun model geçidi kaydı doğrulanamadı. Destek ekibine bildir."),
  guardrail_rule_limit_reached: k("Kural sınırına ulaştın. Kullanmadığın bir kuralı silip tekrar dene."),
  agent_busy: k("Kurumunda şu an çok sayıda asistan çalışıyor. Biraz bekleyip tekrar dene."),
  four_eyes_waiting: k("Bu işlem ikinci onay bekliyor. Başka bir yönetici onaylayınca çalıştırabilirsin."),
  four_eyes_no_edit: k("İkinci onay isteyen işlem düzenlenemez. Vazgeç ve asistandan düzeltilmiş hâlini iste."),
  user_budget_exceeded: k(
    "Bu ayki kullanım sınırın doldu. Yeni ay başında açılır; acilse kurum yöneticinden sınırı artırmasını iste."
  ),
  queue_unavailable: k("İndeksleme kuyruğuna şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene."),
  user_limit_reached: k("Kurumun kullanıcı sınırına ulaştı. Ayrılan birini çıkar veya destekle iletişime geç."),
  idempotency_key_reused: k("Bu istek farklı bilgilerle zaten gönderildi. Sayfayı yenileyip tekrar dene."),
  idempotency_in_progress: k("Aynı istek hâlâ işleniyor. Birkaç saniye bekleyip listeyi yenile."),
  // H11, H13 ve servis hataları (portal ve sohbet adımlarında görünür)
  api_secret_unreadable: k("Bağlantının kimlik bilgisi okunamadı. Bağlantıyı açıp kimlik bilgisini yeniden kaydet."),
  api_timeout: k("Bağlı API zamanında yanıt vermedi. Biraz sonra tekrar dene; sürerse API sahibine haber ver."),
  api_unreachable: k("Bağlı API'ye ulaşılamadı. Adresi ve API'nin açık olduğunu kontrol et."),
  assistant_conflict: k("Aynı anda aynı adla bir asistan oluşturuldu. Sayfayı yenileyip tekrar dene."),
  capacity_full: k("Platform kapasitesi şu an dolu. Kapasite açılınca onay verilebilir."),
  embedding_unavailable: k("Arama şu an yapılamıyor. Birkaç dakika sonra tekrar dene."),
  sandbox_busy: k("Kod çalıştırma şu an meşgul. Biraz bekleyip tekrar dene."),
  browser_unavailable: k(
    "Tarayıcı açılamadı. Kurumun izin verdiği alan adı yoksa Ayarlar › Güvenlik › İnternet erişimi listesine ekle; varsa biraz bekleyip tekrar dene."
  ),
  sandbox_file_not_found: k("Dosya bulunamadı. Kodu yeniden çalıştırıp dosyayı tekrar üret."),
  sandbox_file_too_large: k("Dosya izin verilen boyutu aşıyor. Daha küçük bir dosyayla tekrar dene."),
  sandbox_session_not_found: k("Kod çalıştırma oturumunun süresi doldu. Soruyu yeniden sor."),
  sandbox_unavailable: k("Kod çalıştırma ortamına şu an ulaşılamıyor. Birkaç dakika sonra tekrar dene."),
  sandbox_write_failed: k("Dosya yazılamadı; çalışma alanı dolu olabilir. Daha küçük bir dosyayla tekrar dene."),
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
  // agent-service / API anahtarıyla gelen hatalar (portal göstermez ama kılavuzda geçer)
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
  context_too_long: k(
    "Konuşma ya da okunan dokümanlar modelin sınırını aşıyor. Yeni bir sohbet başlat ya da soruyu daraltıp tekrar dene."
  ),
  model_timeout: k("Model zamanında yanıt vermedi. Soruyu kısaltıp tekrar dene; sürerse destekle iletişime geç."),
  conversation_full: k("Bu sohbet çok uzadı. Yeni sohbet başlat; önceki sohbet geçmişte kalır."),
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
const GUARD_RULES: Record<string, string> = {
  TCKN: k("TC kimlik numarası"),
  VKN: k("vergi kimlik numarası"),
  IBAN: k("IBAN"),
  TELEFON: k("telefon numarası"),
  EPOSTA: k("e-posta adresi"),
  KART: k("kart numarası"),
  PLAKA: k("araç plakası"),
  IP: k("IP adresi"),
  word: k("kurumun gizli ifade listesi"),
  // Anlamsal koruyucu (AK): yalnızca asistanın CEVABI engellenir
  GUARD_TEHDIT: k("tehdit içeriği"),
  GUARD_NEFRET: k("nefret söylemi"),
  GUARD_NEFRET_AYRIMCILIK: k("nefret ya da ayrımcılık içeriği"),
}

export function guardRuleLabel(rule: string): string {
  return GUARD_RULES[rule] ? translate(GUARD_RULES[rule]) : rule
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError && error.code === "key_create_limit") {
    const limit = error.details.find((d) => d.field === "limit")?.issue
    if (limit)
      return translate(
        "Günlük API anahtarı oluşturma sınırını ({{limit}} anahtar) aştın. Sayaç, ilk anahtardan 24 saat sonra sıfırlanır; daha fazlası gerekiyorsa destek ekibinden sınırı artırmasını iste.",
        { limit }
      )
  }
  if (error instanceof ApiError && error.code === "content_blocked") {
    const rule = error.details.find((d) => d.field === "rule")?.issue
    if (rule?.startsWith("GUARD_")) {
      return translate(
        "Asistanın cevabı koruma kuralına takıldı ({{rule}}) ve gösterilmedi. Soruyu farklı biçimde sor.",
        {
          rule: guardRuleLabel(rule),
        }
      )
    }
    if (rule) {
      return translate("Mesajın kurumun koruma kuralına takıldı: {{rule}}. Bu bilgiyi çıkarıp tekrar dene.", {
        rule: guardRuleLabel(rule),
      })
    }
  }
  // İzin listesi sınırı (IE): toplam uzunluk ya da sayı (listedeki ve eklenmek istenen)
  if (error instanceof ApiError && error.code === "sandbox_domain_limit_reached") {
    const get = (field: string) => error.details.find((d) => d.field === field)?.issue
    if (get("reason") === "size")
      return translate(
        "İzin listesi çok uzun: alan adlarının toplam uzunluğu sınırı aşıyor. Uzun adlar yerine joker kullan (*.firma.com.tr) ya da kullanılmayanları kaldır."
      )
    const [limit, current, adding] = [get("limit"), get("current"), get("adding")]
    if (limit && current && adding)
      return translate(
        "İzin listesi sınırı {{limit}} alan adı; listede {{current}} var, {{adding}} yeni alan adı eklenmek istendi. Hiçbiri eklenmedi: listeyi kısalt ya da kullanılmayanları kaldır.",
        { limit, current, adding }
      )
  }
  // Şablon kataloğu (SK, operatör konsolu): kuralın nedeni operatörün kendi girdisine dair, iletiye eklenir
  if (error instanceof ApiError && (error.code === "template_invalid" || error.code === "template_audience_invalid")) {
    const reason = error.details.find((d) => d.field === "reason")?.issue
    if (reason) return translate("{{message}} Neden: {{reason}}", { message: messageForCode(error.code), reason })
  }
  return messageForCode(error instanceof ApiError ? error.code : "unexpected_error")
}

/** Destek talebinde verilecek iz: kullanıcıya küçük yazıyla gösterilir. */
export function errorReference(error: unknown): string | null {
  return error instanceof ApiError ? error.requestId : null
}
