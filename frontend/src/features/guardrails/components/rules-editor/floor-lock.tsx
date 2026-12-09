import { LockIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

/** Tabandan gelen kural: profil gevşetemez (KS T4). */
export function FloorLock() {
  const { t } = useTranslation()
  return (
    <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
      <LockIcon aria-hidden className="size-3" />
      {t("Tabandan")}
    </span>
  )
}
