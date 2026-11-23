import type { UseFormRegisterReturn } from "react-hook-form"
import { useTranslation } from "react-i18next"

import { FormField } from "@/components/shared/form-field"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { assignableRoles, ROLES } from "../roles"
import type { Role } from "../types"

/** Davet ve düzenleme formlarının ortak alanları. Grup–koleksiyon ilişkisi burada anlatılır (docs/10). */
export function RoleGroupsFields({
  idPrefix,
  actorPerms,
  role,
  roleField,
  groupsField,
  errors,
}: {
  idPrefix: string
  actorPerms: readonly string[]
  /** Seçili rol (açıklama satırı için) */
  role: Role
  roleField: UseFormRegisterReturn
  groupsField: UseFormRegisterReturn
  errors: Partial<Record<"role" | "groups", string>>
}) {
  const { t } = useTranslation()
  const options = assignableRoles(actorPerms)
  const help = ROLES.find((r) => r.value === role)?.description
  // Yönetici, sahibi düzenleyemez; yine de mevcut değer listede görünmeli
  const shown = options.some((o) => o.value === role) ? options : ROLES.filter((r) => r.value === role)
  return (
    <>
      <FormField id={`${idPrefix}-role`} label={t("Rol")} error={errors.role} help={help && t(help)}>
        {(aria) => (
          <NativeSelect id={`${idPrefix}-role`} {...aria} {...roleField}>
            {shown.map((r) => (
              <NativeSelectOption key={r.value} value={r.value}>
                {t(r.label)}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        )}
      </FormField>
      <FormField
        id={`${idPrefix}-groups`}
        label={t("Gruplar")}
        error={errors.groups}
        help={t(
          "Virgülle ayır (örnek: finans, ik). Bir koleksiyona grup atanırsa onu yalnızca o gruptakiler görür; grupsuz koleksiyon kurumdaki herkese açıktır."
        )}
      >
        {(aria) => (
          <Input
            id={`${idPrefix}-groups`}
            autoComplete="off"
            spellCheck={false}
            translate="no"
            className="font-mono"
            {...aria}
            {...groupsField}
          />
        )}
      </FormField>
    </>
  )
}
