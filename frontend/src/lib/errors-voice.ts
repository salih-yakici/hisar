/** Ses hizmetinin hata kodları (ADR-088, SES): `errors.ts`'deki tek tabloya katılır (ERROR_MESSAGES). */
import { k } from "@/lib/i18n"

/** Ses seçicide "Dinle" hız sınırına takılınca (`rate_limited` 429, kişi başına saatlik sınır; GSS Kabul 5). */
export const VOICE_PREVIEW_LIMIT = k("Saatlik dinleme sınırına ulaştın; biraz sonra yeniden dene.")

export const VOICE_ERRORS: Record<string, string> = {
  audio_too_large: k("Ses dosyası çok büyük. Kaydı bölüp parça parça gönder."),
  text_too_long: k("Metin çok uzun. Metni parçalara bölüp ayrı ayrı seslendir."),
  unknown_voice: k("Bu ses bulunamadı. Ses listesinden bir ses seç."),
  speech_disabled: k("Ses hizmeti bu kurulumda kapalı. Operatörden ses modellerini açmasını iste."),
  speech_unavailable: k("Ses modeline şu an ulaşılamıyor. Biraz sonra tekrar dene."),
  streaming_unavailable: k("Akışlı seslendirme bu kurulumda kapalı. İsteği akış olmadan gönder."),
  lexicon_entry_exists: k("Bu yazılış sözlükte zaten var. Var olan kaydı düzenle."),
  central_term_exists: k("Bu yazılış merkezi sözlükte zaten var. Var olan kaydı düzenle."),
  lexicon_limit_reached: k("Sözlük dolu. Kullanılmayan kayıtları silip tekrar ekle."),
  voice_exists: k("Bu adla bir ses zaten var. Başka bir ad seç."),
  voice_limit_reached: k("Kurumun ses sınırı doldu. Kullanılmayan bir sesi geri çekip tekrar dene."),
  invalid_voice_state: k("Ses bu durumda bu işleme açık değil. Sayfayı yenileyip durumu kontrol et."),
  four_eyes_required: k("Sesi oluşturan kişi onaylayamaz. Başka bir yöneticiden onay iste."),
  voice_unavailable: k("Bu ses şu an kullanıma kapalı (onay bekliyor, askıda ya da geri çekildi). Başka bir ses seç."),
  voice_engine_unavailable: k("Ses modeline şu an ulaşılamıyor. Biraz sonra tekrar dene."),
  watermark_disabled: k(
    "Ses filigran servisi bu kurulumda tanımlı değil; ses filigransız verilmez. Operatöre haber ver."
  ),
  watermark_unavailable: k("Ses filigran servisine ulaşılamıyor; ses filigransız verilmez. Biraz sonra tekrar dene."),
  call_records_disabled: k("Sesli görüşme kaydı bu kurulumda kapalı. Operatöre haber ver."),
  voice_not_allowed: k(
    "Bu asistanın sesi senin grubuna açık değil. Yöneticinden sesin erişimini ya da asistanın sesini değiştirmesini iste."
  ),
  voice_channel_off: k("Bu asistanda ses kanalı kapalı. Sihirbazın Yetenekler adımından aç."),
  design_limit: k("Saatlik aday üretme sınırı doldu. Biraz sonra tekrar dene."),
  batch_limit: k("Kurumunda bitmemiş toplu iş sınırı dolu. Biri bitince ya da iptal edince tekrar dene."),
  batch_file_limit: k("Bu toplu işe daha fazla kayıt eklenemez. Kalanlar için yeni bir iş aç."),
  invalid_batch_state: k("Toplu iş bu işlem için uygun durumda değil. Sayfayı yenileyip tekrar dene."),
  batch_item_error: k("Kayıt işlenirken beklenmeyen bir hata oluştu. Kaydı yeni bir işte tekrar dene."),
  batch_item_unavailable: k("Ses hizmeti bu kayıt için yanıt vermedi. Kaydı yeni bir işte tekrar dene."),
  batch_audio_missing: k("Kayıt dosyası bulunamadı. Dosyayı yeniden yükle."),
  batch_key_invalid: k("Toplu işin anahtarı geçersiz. İşi yeniden oluşturup başlat."),
  call_key_invalid: k("Görüşmenin anahtarı geçersiz olduğu için analiz yapılamadı. Yeni görüşmeler etkilenmez."),
  call_analysis_error: k("Görüşme analiz edilirken beklenmeyen bir hata oluştu. Yeni görüşmeler etkilenmez."),
  call_analysis_unavailable: k(
    "Model denemelere rağmen yanıt vermediği için analiz yapılamadı. Yeni görüşmeler etkilenmez."
  ),
  invalid_model_output: k("Model analizi beklenen biçimde döndürmedi. Kaydı yeniden işlemeyi dene."),
  unreadable_audio: k("Ses dosyası okunamadı. WAV, FLAC, MP3 ya da OGG dosyası yükle."),
  consent_link_invalid: k("Bağlantı geçersiz ya da süresi dolmuş. Kurumundan yeni bir bağlantı iste."),
  phrase_not_verified: k("Önce doğrulama cümlesini sesli oku."),
  voice_sample_invalid: k("Kayıt uygun değil. Süreye dikkat ederek yeniden kaydet."),
  voice_model_not_allowed: k("Kurumunun bu ses modeline erişimi yok. Operatörden model iznini güncellemesini iste."),
  call_outcome_not_found: k(
    "Bu görüşmenin kayıtlı bir sonucu yok. Görüşme kimliğini ve asistanın sonuç ayarını kontrol et."
  ),
  analysis_pending: k("Görüşmenin analizi henüz bitmedi. Birkaç dakika sonra tekrar dene."),
}
