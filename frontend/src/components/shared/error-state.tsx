import { Button } from "@/components/ui/button"
import { errorMessage, errorReference } from "@/lib/errors"

/** Hata: Türkçe, ne yapılacağını söyleyen mesaj + tekrar dene; destek için istek kimliği. */
export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const reference = errorReference(error)
  return (
    <div role="alert" className="flex flex-col items-start gap-3 rounded-lg border bg-card p-6">
      <p>{errorMessage(error)}</p>
      <div className="flex flex-wrap items-center gap-3">
        {onRetry && (
          <Button variant="outline" onClick={onRetry}>
            Tekrar dene
          </Button>
        )}
        {reference && (
          <span className="font-mono text-xs text-muted-foreground" translate="no">
            İstek kimliği: {reference}
          </span>
        )}
      </div>
    </div>
  )
}
