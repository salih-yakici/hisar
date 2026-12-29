import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { skillKindValues, type components } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"

/** Tür etiketleri: rozet, kart satırı ve tür listesi. */
export const KIND_LABEL = enumMap(skillKindValues)<string>({ task: k("Görev"), format: k("Biçim") })

/** Skill türü (ADR-045): görev = gerektiğinde yüklenir, biçim = talimata her zaman eklenir. */
export function KindBadge({ kind }: { kind: components["schemas"]["SkillKind"] }) {
  const { t } = useTranslation()
  return <StatusBadge tone="neutral">{t(KIND_LABEL[kind])}</StatusBadge>
}
