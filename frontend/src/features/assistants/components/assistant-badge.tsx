import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"

/** docs/07: "Doğrulanmış şablon" yalnızca değerlendirme setini geçmiş, değiştirilmemiş şablon kopyası. */
export function AssistantBadge({ verified }: { verified: boolean }) {
  const { t } = useTranslation()
  return verified ? (
    <StatusBadge tone="success">{t("Doğrulanmış şablon")}</StatusBadge>
  ) : (
    <StatusBadge tone="neutral">{t("Özel asistan")}</StatusBadge>
  )
}

export function TemplateBadge({ verified }: { verified: boolean }) {
  const { t } = useTranslation()
  return verified ? (
    <StatusBadge tone="success">{t("Doğrulanmış")}</StatusBadge>
  ) : (
    <StatusBadge tone="neutral">{t("Önizleme")}</StatusBadge>
  )
}

/** "Koruma kapalı" (KYR, ADR-104 Ek 6 madde 5a): asistanda profil kuralları uygulanmıyor; listede ve kartta görünür. */
export function GuardOffBadge() {
  const { t } = useTranslation()
  return <StatusBadge tone="warning">{t("Koruma kapalı")}</StatusBadge>
}
