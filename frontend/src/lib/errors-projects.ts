/** Kişisel proje alanı hata kodları (KPA): `errors.ts`'deki tek tabloya katılır (ERROR_MESSAGES).
 * 404 metni varlığı ele vermez: silinmiş ile başkasının projesi aynı cümle; kurum yöneticisinin de açamadığını söyler. */
import { k } from "@/lib/i18n"

export const PROJECT_ERRORS: Record<string, string> = {
  project_not_found: k(
    "Bu proje silinmiş ya da sana ait değil. Projeler yalnızca sahibine görünür; kurum yöneticileri de açamaz."
  ),
  project_limit_reached: k(
    "Proje sınırına ulaştın. Yeni proje açmak için kullanmadığın bir projeyi sil; sınırı kurum yöneticin belirler."
  ),
  projects_disabled: k(
    "Kurum yöneticin projeleri kapattı. Projelerin silinmedi; yeniden açıldığında burada görünür. Sohbet etmeye genel sohbetten devam edebilirsin."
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
