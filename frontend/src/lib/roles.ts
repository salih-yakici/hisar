/**
 * Rol etiketleri ve açıklamaları tek yerde (SON F0, D2): kullanıcılar sayfası ve analitik kullanıcı paneli aynı metni
 * gösterir. Üretilen değer kümesine anahtarlı (`enumMap(roleValues)`): yeni rolde satır eksikse derleme kırılır.
 * Satır sırası arayüzdeki gösterim sırasıdır (en dar yetkiden en genişe). Rol adıyla karşılaştırma burada yapılmaz
 * (`features/users/roles.ts`, §7.18).
 */
import { roleValues, type components } from "@/lib/api-types.gen"
import { enumMap, nonNullValues } from "@/lib/enum-map"
import { k } from "@/lib/i18n"

type Role = components["schemas"]["Role"]

export const ROLE_INFO = enumMap(roleValues)<{ label: string; description: string }>({
  member: { label: k("Üye"), description: k("Asistanları ve dokümanları kullanır; ayarları değiştiremez.") },
  admin: { label: k("Yönetici"), description: k("Anahtar, kişi ve koleksiyonları yönetir.") },
  owner: { label: k("Sahip"), description: k("Yönetici yetkileri + sahip atama. Kurumda en az bir sahip kalır.") },
})

/** Sunucudan gelen dize bilinen bir rol mü (tip yüklemli denetim; `as` yok). */
export const isRole = (value: string): value is Role => nonNullValues(roleValues).some((r) => r === value)

/** Rolün etiket anahtarı (`t()` ile çevrilir). */
export const roleLabel = (role: Role): string => ROLE_INFO[role].label
