/** Kurum rolleri ve gruplarının hata kodları (YT2): `errors.ts`'deki tek tabloya katılır (ERROR_MESSAGES). */
import { k } from "@/lib/i18n"

export const ACCESS_ERRORS: Record<string, string> = {
  role_permission_limit: k("Bir rolde bu kadar izin olamaz. Bazı izinleri çıkar ya da işi iki role böl."),
  system_role_locked: k("Sistem rolleri değiştirilemez. Farklı bir izin kümesi için kendi rolünü oluştur."),
  permission_not_held: k("Sahip olmadığın bir izni veremezsin. Bu izni taşıyan bir yöneticiden yardım iste."),
  self_access_change: k("Kendi rolünü ya da grubunu değiştiremezsin. Başka bir yöneticiden iste."),
  role_exists: k("Bu anahtarla bir rol zaten var. Başka bir anahtar seç ya da var olan rolü düzenle."),
  group_exists: k("Bu adla bir grup zaten var. Başka bir ad seç ya da var olan grubu kullan."),
  group_not_found: k("Grup bulunamadı. Silinmiş olabilir; listeyi yenile."),
}
