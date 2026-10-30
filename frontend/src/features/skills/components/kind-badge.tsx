import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"

/** Skill türü (ADR-045): görev = gerektiğinde yüklenir, biçim = talimata her zaman eklenir. */
export function KindBadge({ kind }: { kind: "format" | "task" }) {
  const { t } = useTranslation()
  return <StatusBadge tone="neutral">{kind === "task" ? t("Görev") : t("Biçim")}</StatusBadge>
}
