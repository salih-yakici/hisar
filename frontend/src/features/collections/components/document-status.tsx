import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { messageForCode } from "@/lib/errors"
import { lookup } from "@/lib/lookup"
import { STATUS, statusDetail } from "../status"
import type { DocumentItem } from "../types"

/** Rozet + açıklama: sıradaki yer ya da başarısızlık sebebi (docs/10: "işlenemedi" yetmez). */
export function DocumentStatus({ document: d }: { document: DocumentItem }) {
  const { t } = useTranslation()
  const s = lookup(STATUS, d.status) ?? STATUS.pending
  const detail = d.status === "failed" && d.error ? messageForCode(d.error) : statusDetail(d)
  return (
    <span className="flex min-w-0 flex-col items-start gap-1">
      <StatusBadge tone={s.tone}>{t(s.label)}</StatusBadge>
      {detail && (
        <span className={d.status === "failed" ? "text-xs text-destructive" : "text-xs text-muted-foreground"}>
          {detail}
        </span>
      )}
    </span>
  )
}
