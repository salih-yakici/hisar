import { Link } from "@tanstack/react-router"

import { StatusBadge } from "@/components/shared/status-badge"
import { formatBytes, formatDate, formatNumber } from "@/lib/format"
import type { Collection } from "../types"

/** docs/10: ad, doküman sayısı, toplam boyut, erişim grupları, son güncelleme. Kartın tamamı bağlantı. */
export function CollectionCard({ collection: c }: { collection: Collection }) {
  return (
    <Link
      to="/koleksiyonlar/$collectionId"
      params={{ collectionId: c.id }}
      className="group flex min-w-0 flex-col gap-3 rounded-lg border bg-card p-5 transition-[border-color] duration-[120ms] outline-none hover:border-border-strong focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      <div className="flex min-w-0 flex-col gap-1">
        <h2 className="truncate text-[15px] font-medium">{c.name}</h2>
        <p className="line-clamp-2 min-h-[2lh] text-[13px] text-muted-foreground">{c.description || "Açıklama yok"}</p>
      </div>
      <dl className="grid grid-cols-2 gap-2 text-[13px]">
        <div>
          <dt className="text-xs text-muted-foreground">Doküman</dt>
          <dd className="tabular-nums">
            {formatNumber(c.ready_count)}
            {c.document_count !== c.ready_count && (
              <span className="text-muted-foreground"> / {formatNumber(c.document_count)}</span>
            )}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-muted-foreground">Boyut</dt>
          <dd className="tabular-nums">{formatBytes(c.total_bytes)}</dd>
        </div>
      </dl>
      <div className="mt-auto flex flex-wrap items-center justify-between gap-2">
        <span className="flex flex-wrap gap-1">
          {c.allowed_groups.length ? (
            c.allowed_groups.map((g) => (
              <StatusBadge key={g} tone="neutral">
                <span className="font-mono" translate="no">
                  {g}
                </span>
              </StatusBadge>
            ))
          ) : (
            <StatusBadge tone="neutral">Herkes</StatusBadge>
          )}
        </span>
        <span className="text-xs text-muted-foreground">{formatDate(c.updated_at)}</span>
      </div>
    </Link>
  )
}
