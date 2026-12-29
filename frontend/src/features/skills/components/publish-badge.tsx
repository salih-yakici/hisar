import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import type { TenantSkill } from "../api"

/** Kurum skill'inin yayın durumu (kart ve önizleme). */
export function PublishBadge({ skill }: { skill: TenantSkill }) {
  const { t } = useTranslation()
  if (skill.published_version == null) return <StatusBadge tone="warning">{t("Yayınlanmadı")}</StatusBadge>
  if (skill.has_unpublished_changes)
    return (
      <StatusBadge tone="warning">
        {t("v{{version}} · değişiklik var", { version: skill.published_version })}
      </StatusBadge>
    )
  return <StatusBadge tone="success">{t("Yayında: v{{version}}", { version: skill.published_version })}</StatusBadge>
}
