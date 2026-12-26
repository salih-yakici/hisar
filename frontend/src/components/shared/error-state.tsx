import { useTranslation } from "react-i18next"

import { WarningNote } from "@/components/shared/warning-note"
import { Button } from "@/components/ui/button"
import { errorMessage, errorReference } from "@/lib/errors"

/** Hata: seçili dilde, ne yapılacağını söyleyen mesaj + tekrar dene; destek için istek kimliği. `note`: iletinin
 * altındaki uyarı satırı. */
export function ErrorState({ error, onRetry, note }: { error: unknown; onRetry?: () => void; note?: string | null }) {
  const reference = errorReference(error)
  const { t } = useTranslation()
  return (
    <div role="alert" className="flex flex-col items-start gap-3 rounded-lg border bg-card p-6">
      <p>{errorMessage(error)}</p>
      {note && <WarningNote>{note}</WarningNote>}
      <div className="flex flex-wrap items-center gap-3">
        {onRetry && (
          <Button variant="outline" onClick={onRetry}>
            {t("Tekrar dene")}
          </Button>
        )}
        {reference && (
          <span className="font-mono text-xs text-muted-foreground" translate="no">
            {t("İstek kimliği: {{id}}", { id: reference })}
          </span>
        )}
      </div>
    </div>
  )
}
