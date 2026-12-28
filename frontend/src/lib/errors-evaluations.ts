/** Değerlendirme seti, koşusu ve soru önerisi hata kodları: `errors.ts`'deki tek tabloya katılır (ERROR_MESSAGES). */
import { k } from "@/lib/i18n"

export const EVALUATION_ERRORS: Record<string, string> = {
  eval_case_limit_reached: k("Değerlendirme setinde soru sınırına ulaştın. Bazı soruları çıkarıp tekrar kaydet."),
  eval_set_empty: k("Değerlendirme seti boş. Önce soru ekleyip kaydet."),
  eval_run_active: k("Bu asistan için bir değerlendirme zaten sürüyor. Bitmesini bekle ya da durdur."),
  eval_run_limit_reached: k("Günlük değerlendirme sınırına ulaşıldı. Yarın tekrar dene ya da destekle iletişime geç."),
  eval_run_not_done: k("Yalnızca biten değerlendirmeler karşılaştırılır. Koşunun bitmesini bekle."),
  eval_compare_same_run: k("Karşılaştırmak için iki farklı koşu seç."),
  eval_same_settings: k(
    "İki taraf aynı ayarda; formda bir ayarı değiştir. Skill içeriğindeki değişiklik burada ayar sayılmaz."
  ),
  eval_role_insufficient: k(
    "Karşılaştırma arka planda rolünün yetkisiyle koşar; rolün bu asistanı denemeye yetmiyor. Kurum yöneticinden iste."
  ),
  eval_no_documents: k("Asistanın bağlı koleksiyonlarında hazır doküman yok. Önce doküman yükle ve asistana bağla."),
  eval_no_text: k(
    "Bağlı dokümanlarda soru çıkarmaya yetecek metin yok. Daha ayrıntılı bir doküman bağla ya da soruları elle ekle."
  ),
  eval_suggestion_failed: k("Soru önerisi üretilemedi. Biraz sonra tekrar dene."),
  unsupported_eval_file: k("Dosya okunamadı. Excel (.xlsx) ya da CSV yükle; şablonu indirip kullanabilirsin."),
  eval_candidate_closed: k("Bu aday zaten değerlendirildi. Listeyi yenile."),
  eval_case_duplicate: k("Bu soru sette zaten var. Soruyu değiştir ya da adayı yoksay."),
}
