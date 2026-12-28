import type { ReactNode } from "react"
import { GeneratedArt } from "@/components/shared/generated-art"

/**
 * DNA › Boş durumlar: tek cümlelik açıklama + birincil eylem + isteğe bağlı ikincil bağlantı.
 * İkon YOK. "Kayıt yok" değil, ne yapılacağını söyler (docs/10 kural 4). Ana listelerin ilk boş hâlinde `art` ile
 * addan üretilen manzara (DNA › Kart görseli; dekoratif).
 */
export function EmptyState({
  title,
  description,
  action,
  secondary,
  art,
}: {
  /** Açıklamadan ayrı kalın satır; yalnız açıklama tek başına yetmiyorsa */
  title?: string
  description: string
  action?: ReactNode
  secondary?: ReactNode
  art?: string
}) {
  return (
    <div className="flex flex-col items-start gap-4 rounded-lg border border-dashed bg-card p-8">
      {art && <GeneratedArt seed={art} className="h-24 w-full max-w-md overflow-hidden rounded-md" />}
      <div className="flex flex-col gap-1">
        {title && <p className="font-semibold">{title}</p>}
        <p className="max-w-prose text-muted-foreground">{description}</p>
      </div>
      {(action || secondary) && (
        <div className="flex flex-wrap items-center gap-3">
          {action}
          {secondary}
        </div>
      )}
    </div>
  )
}
