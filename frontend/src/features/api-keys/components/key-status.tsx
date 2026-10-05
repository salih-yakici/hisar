import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"

export function KeyStatus({ status }: { status: string }) {
  const { t } = useTranslation()
  return status === "active" ? (
    <StatusBadge tone="success">{t("Etkin")}</StatusBadge>
  ) : (
    <StatusBadge tone="danger">{t("Engelli")}</StatusBadge>
  )
}
