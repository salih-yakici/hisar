/** Kişisel proje alanı hata kodları (KPA): `errors.ts`'deki tek tabloya katılır (ERROR_MESSAGES).
 * 404 metni varlığı ele vermez: silinmiş, hiç paylaşılmamış ve paylaşımı kalkmış proje aynı cümle. */
import { k } from "@/lib/i18n"

export const PROJECT_ERRORS: Record<string, string> = {
  project_not_found: k(
    "Bu proje silinmiş olabilir ya da seninle paylaşılmıyor. Projeyi yalnızca sahibi ve paylaştığı kişiler açar; kurum yöneticiliği tek başına yetmez. Açman gerekiyorsa proje sahibinden seni eklemesini iste."
  ),
  project_limit_reached: k(
    "Proje sınırına ulaştın. Yeni proje açmak için kullanmadığın bir projeyi sil; sınırı kurum yöneticin belirler."
  ),
  projects_disabled: k(
    "Kurum yöneticin projeleri kapattı. Projelerin silinmedi; yeniden açıldığında burada görünür. Sohbet etmeye genel sohbetten devam edebilirsin."
  ),
  // Hazır prompt'lar (PPY): 404 metni silinmiş ile başka projenin prompt'unu ayırmaz
  project_prompt_not_found: k("Bu hazır prompt bulunamadı; silinmiş olabilir. Sayfayı yenileyip tekrar dene."),
  project_prompt_limit_reached: k(
    "Bu projeye daha fazla hazır prompt eklenemiyor. Yer açmak için kullanmadığın bir hazır prompt'u sil; sınırı kurum yöneticin belirler."
  ),
  // Paylaşım (PPY Aşama 2): çakışma paylaşım listesi değişince de çıkar; "başkası talimatı değiştirdi" denmez
  project_conflict: k(
    "Sen düzenlerken bu proje değişti, bu yüzden değişikliğin kaydedilmedi. Projenin güncel hâline bakıp yeniden kaydet."
  ),
  project_sharing_disabled: k(
    "Kurumunda proje paylaşımı kapalı. Paylaşımlar silinmedi; yeniden açılınca geri gelir. Kendi projelerini kullanmaya devam edebilirsin; paylaşımın açılması için kurum yöneticine yaz."
  ),
}

/** Proje talimatı kayıtta koruma engeline takıldı (`content_blocked`): mesajın değil talimatın metni (KPA maketi). */
export const INSTRUCTIONS_BLOCKED = {
  reason: k(
    "Talimat kurumunun güvenlik kurallarına takıldı ve kaydedilmedi. Neden: {{reason}}. Talimatı düzenleyip yeniden kaydet. Bu kuralları kurumunun yöneticileri belirler."
  ),
  plain: k(
    "Talimat kurumunun güvenlik kurallarına takıldı ve kaydedilmedi. Talimatı düzenleyip yeniden kaydet. Bu kuralları kurumunun yöneticileri belirler."
  ),
} as const
