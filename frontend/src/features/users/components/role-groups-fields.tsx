import type { UseFormRegisterReturn } from "react-hook-form"

import { FormField } from "@/components/shared/form-field"
import { Input } from "@/components/ui/input"
import { NativeSelect, NativeSelectOption } from "@/components/ui/native-select"
import { assignableRoles, ROLES } from "../roles"
import type { Role } from "../types"

/** Davet ve düzenleme formlarının ortak alanları. Grup–koleksiyon ilişkisi burada anlatılır (docs/10). */
export function RoleGroupsFields({
  idPrefix,
  actorRole,
  role,
  roleField,
  groupsField,
  errors,
}: {
  idPrefix: string
  actorRole: Role | null
  /** Seçili rol (açıklama satırı için) */
  role: Role
  roleField: UseFormRegisterReturn
  groupsField: UseFormRegisterReturn
  errors: { role?: string; groups?: string }
}) {
  const options = assignableRoles(actorRole)
  // Yönetici, sahibi düzenleyemez; yine de mevcut değer listede görünmeli
  const shown = options.some((o) => o.value === role) ? options : ROLES.filter((r) => r.value === role)
  return (
    <>
      <FormField
        id={`${idPrefix}-role`}
        label="Rol"
        error={errors.role}
        help={ROLES.find((r) => r.value === role)?.description}
      >
        {(aria) => (
          <NativeSelect id={`${idPrefix}-role`} {...aria} {...roleField}>
            {shown.map((r) => (
              <NativeSelectOption key={r.value} value={r.value}>
                {r.label}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        )}
      </FormField>
      <FormField
        id={`${idPrefix}-groups`}
        label="Gruplar"
        error={errors.groups}
        help="Virgülle ayır (örnek: finans, ik). Bir koleksiyona grup atanırsa onu yalnızca o gruptakiler görür; grupsuz koleksiyon kurumdaki herkese açıktır."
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
