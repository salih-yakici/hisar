import type { ReactNode } from "react"

/**
 * DNA › Boş durumlar: tek cümlelik açıklama + birincil eylem + isteğe bağlı ikincil bağlantı.
 * İkon YOK. "Kayıt yok" değil, ne yapılacağını söyler (docs/10 kural 4).
 */
export function EmptyState({
  description,
  action,
  secondary,
}: {
  description: string
  action?: ReactNode
  secondary?: ReactNode
}) {
  return (
    <div className="flex flex-col items-start gap-4 rounded-lg border border-dashed bg-card p-8">
      <p className="max-w-prose text-muted-foreground">{description}</p>
      {(action || secondary) && (
        <div className="flex flex-wrap items-center gap-3">
          {action}
          {secondary}
        </div>
      )}
    </div>
  )
}
