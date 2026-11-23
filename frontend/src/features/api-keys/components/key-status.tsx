import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import type { ApiKey } from "../types"

export function KeyStatus({ status }: { status: ApiKey["status"] }) {
  const { t } = useTranslation()
  return status === "active" ? (
    <StatusBadge tone="success">{t("Etkin")}</StatusBadge>
  ) : (
    <StatusBadge tone="danger">{t("Engelli")}</StatusBadge>
  )
}
