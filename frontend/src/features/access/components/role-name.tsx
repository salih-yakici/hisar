import { InfoIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { SYSTEM_ROLE_LABELS } from "@/lib/permission-labels"
import type { TenantRole } from "../types"
import { lookup } from "@/lib/lookup"

/** Rolün ekrandaki adı: sistem rolü çevrilir (Sahip, Yönetici, Üye), kurum rolü kendi görünen adıyla. */
export function RoleName({ role }: { role: Pick<TenantRole, "key" | "system" | "display_name"> }) {
  const { t } = useTranslation()
  const system = role.system ? lookup(SYSTEM_ROLE_LABELS, role.key) : undefined
  return <>{system ? t(system) : role.display_name || role.key}</>
}

/** K5: izin değişikliği kişinin oturumuna belirteç yenilenince yansır. */
export function AccessChangeNote() {
  const { t } = useTranslation()
  return (
    <p className="flex items-start gap-2 text-xs text-muted-foreground">
      <InfoIcon aria-hidden className="mt-px size-3.5 shrink-0" />
      {t("Değişiklik kişilerin oturumunda en geç 5 dakikada etkinleşir; yeni girişte hemen.")}
    </p>
  )
}
