import { Link } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { ProgressMeter } from "@/components/shared/progress-meter"
import { StatusBadge } from "@/components/shared/status-badge"
import { GlassBadge, STRETCHED_LINK, VisualCard } from "@/components/shared/visual-card"
import { formatBytes, formatDate, formatNumber } from "@/lib/format"
import { k } from "@/lib/i18n"
import type { Collection } from "../types"

/** Kişinin kademesi kartta (kullanan için rozet yok: kartı görmesi kullandığı demek). */
const ACCESS_LABEL: Record<string, string> = { view: k("Görür"), edit: k("Düzenler"), delete: k("Siler") }

/** Koleksiyon kartı (DNA › Görsel kart ızgarası): hazırlık durumu, doküman/boyut, hazır oranı, gruplar. */
export function CollectionCard({ collection: c }: { collection: Collection }) {
  const { t } = useTranslation()
  const processing = c.document_count - c.ready_count - c.failed_count
  const badge = c.archived_at ? (
    <GlassBadge tone="warning">{t("Arşivde")}</GlassBadge>
  ) : c.document_count === 0 ? (
    <GlassBadge>{t("Boş")}</GlassBadge>
  ) : processing > 0 ? (
    <GlassBadge tone="warning">{t("İşleniyor")}</GlassBadge>
  ) : c.failed_count > 0 ? (
    <GlassBadge tone="warning">{t("{{count}} işlenemedi", { count: c.failed_count })}</GlassBadge>
  ) : (
    <GlassBadge tone="success">{t("Hazır")}</GlassBadge>
  )
  return (
    <VisualCard
      seed={c.id}
      badge={badge}
      code={`KOL-${c.id.slice(0, 4)}`}
      title={c.name}
      titleLink={(title) => (
        <Link to="/collections/$collectionId" params={{ collectionId: c.id }} className={STRETCHED_LINK}>
          {title}
        </Link>
      )}
    >
      <p className="line-clamp-2 min-h-[2lh] text-[13px] text-muted-foreground">{c.description || t("Açıklama yok")}</p>
      <ProgressMeter
        label={t("Aramaya hazır")}
        value={c.ready_count}
        max={c.document_count}
        detail={
          c.document_count
            ? t("{{ready}} / {{total}} doküman", {
                ready: formatNumber(c.ready_count),
                total: formatNumber(c.document_count),
              })
            : t("Doküman yok")
        }
      />
      <div className="border-t" />
      <dl className="grid grid-cols-2 gap-3">
        <div>
          <dt className="text-xs text-muted-foreground">{t("Toplam boyut")}</dt>
          <dd className="font-semibold tabular-nums">{formatBytes(c.total_bytes)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted-foreground">{t("Güncelleme")}</dt>
          <dd className="font-semibold tabular-nums">{formatDate(c.updated_at)}</dd>
        </div>
      </dl>
      <div className="mt-auto flex flex-wrap gap-1">
        {c.allowed_groups.length ? (
          c.allowed_groups.map((g) => (
            <StatusBadge key={g} tone="neutral">
              <span className="font-mono" translate="no">
                {g}
              </span>
            </StatusBadge>
          ))
        ) : (
          <StatusBadge tone="neutral">{t("Kurumdaki herkes")}</StatusBadge>
        )}
        {c.access !== "use" && <StatusBadge tone="neutral">{t(ACCESS_LABEL[c.access] ?? "")}</StatusBadge>}
      </div>
    </VisualCard>
  )
}
