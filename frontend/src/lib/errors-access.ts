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
  role_limit_reached: k("Kurum rolü sınırına ulaştın. Kullanılmayan bir rolü silip tekrar dene."),
  group_limit_reached: k("Grup sınırına ulaştın. Kullanılmayan bir grubu silip tekrar dene."),
  role_in_use: k("Bu rol kişilere ya da gruplara verilmiş. Silmeyi onaylarsan onlardan da kalkar."),
  group_in_use: k("Grupta üye ya da rol var. Silmeyi onaylarsan üyeler bu gruptan gelen izinleri kaybeder."),
  group_sole_access: k(
    "Grup bazı asistan ya da koleksiyonların tek erişim grubu; silinirse onlar herkese açılır. Önce erişimlerini değiştir."
  ),
  group_too_deep: k("Grup ağacı bu kadar derin olamaz. Daha üst bir grubun altında aç."),
}
