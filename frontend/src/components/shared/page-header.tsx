import type { ReactNode } from "react"

import { useDocumentTitle } from "@/hooks/use-document-title"

/** DNA › Tipografi: sayfa başlığı 24–28px/600, açıklama ikincil ton. */
export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string
  description?: ReactNode
  actions?: ReactNode
}) {
  useDocumentTitle(title)
  return (
    <div className="flex flex-wrap items-start justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-2xl leading-[1.25] font-semibold tracking-tight text-balance break-words sm:text-display">
          {title}
        </h1>
        {description && <p className="mt-1 text-muted-foreground">{description}</p>}
      </div>
      {actions && <div className="flex min-w-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}
