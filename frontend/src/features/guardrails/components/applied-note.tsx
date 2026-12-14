/** Kayıtta "uygulanacak" özeti: uygula kipinde taban ∪ profil, izle kipinde yalnızca taban. */
import { useTranslation } from "react-i18next"

import { appliedSummary } from "../rules"
import type { GuardPolicy, GuardRules } from "../types"

export function AppliedNote({ policy, floor }: { policy: GuardPolicy; floor: GuardRules }) {
  const { t } = useTranslation()
  const s = appliedSummary(policy, floor)
  const counts = t("{{block}} engel, {{flag}} işaret, {{mask}} maske kuralı", {
    block: s.block,
    flag: s.flag,
    mask: s.mask,
  })
  return (
    <p className="text-sm">
      {policy.mode === "enforce"
        ? t("Kaydedince uygulanacak: {{counts}}.", { counts })
        : t("İzle kipi: profilin kuralları yalnızca sayılır. Tabandan uygulanacak: {{counts}}.", { counts })}
    </p>
  )
}
