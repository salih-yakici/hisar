/** Kurum rolleri ve gruplarının hata kodları (YT2): `errors.ts`'deki tek tabloya katılır (ERROR_MESSAGES). */
import { k } from "@/lib/i18n"

export const ACCESS_ERRORS: Record<string, string> = {
  role_permission_limit: k("Bir rolde bu kadar izin olamaz. Bazı izinleri çıkar ya da işi iki role böl."),
  system_role_locked: k("Sistem rolleri değiştirilemez. Farklı bir izin kümesi için kendi rolünü oluştur."),
  permission_not_held: k("Sahip olmadığın bir izni veremezsin. Bu izni taşıyan bir yöneticiden yardım iste."),
  self_access_change: k("Kendi rolünü ya da grubunu değiştiremezsin. Başka bir yöneticiden iste."),
}
