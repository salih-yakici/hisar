/** Sürüm geçmişi ve sürüm ayrıntısı; eski sürüme dönüş. */
import { useState } from "react"
import { HistoryIcon, RotateCcwIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { cn } from "cn"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { useRestoreVersion, useVersion, useVersions } from "../../hooks/use-assistants"
import { diffDefinitions } from "../../lifecycle"
import type { Assistant } from "../../types"
import { DiffView } from "./diff-view"
import { ExportTemplateButton } from "./export-template"

/** Sürümler (Dene ve yayınla sekmesi): liste, seçilen sürümün taslakla farkı, "Bu sürüme dön". */
export function VersionsPanel({ assistant }: { assistant: Assistant }) {
  const { t } = useTranslation()
  const versions = useVersions(assistant.id)
  const [selected, setSelected] = useState<number | null>(null)
  if (versions.isPending) return <LoadingSkeleton rows={4} />
  if (versions.isError) return <ErrorState error={versions.error} onRetry={() => void versions.refetch()} />
  if (versions.data.length === 0) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-dashed p-5">
        <p className="text-sm text-muted-foreground">
          {t(
            "Henüz yayın yok. Taslağı yayınlayınca her yayın burada bir sürüm olarak kalır; istediğinde eskisine dönersin."
          )}
        </p>
        <ExportTemplateButton id={assistant.id} slug={assistant.slug} />
      </div>
    )
  }
  const current = selected ?? versions.data.find((v) => !v.active)?.version ?? versions.data[0].version
  return (
    <div className="grid gap-4 lg:grid-cols-[minmax(0,280px)_minmax(0,1fr)]">
      <ul className="flex flex-col gap-1" aria-label={t("Sürümler")}>
        {versions.data.map((v) => (
          <li key={v.version}>
            <button
              type="button"
              aria-pressed={v.version === current}
              onClick={() => setSelected(v.version)}
              className={cn(
                "flex w-full flex-col gap-0.5 rounded-lg border px-3 py-2 text-left text-sm transition-colors hover:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
                v.version === current && "border-primary bg-primary/5"
              )}
            >
              <span className="flex items-center gap-2">
                <span className="font-medium">v{v.version}</span>
                {v.active && <StatusBadge tone="success">{t("Yayında")}</StatusBadge>}
                {v.test && !v.active && <StatusBadge tone="neutral">{t("Testte")}</StatusBadge>}
              </span>
              <span className="line-clamp-2 break-words">{v.note}</span>
              <span className="text-xs text-muted-foreground">{formatDateTime(v.published_at)}</span>
            </button>
          </li>
        ))}
      </ul>
      <VersionDetail key={current} assistant={assistant} version={current} />
    </div>
  )
}
function VersionDetail({ assistant, version }: { assistant: Assistant; version: number }) {
  const { t } = useTranslation()
  const detail = useVersion(assistant.id, version)
  const restore = useRestoreVersion()
  const [confirming, setConfirming] = useState(false)
  if (detail.isPending) return <LoadingSkeleton rows={4} />
  if (detail.isError) return <ErrorState error={detail.error} onRetry={() => void detail.refetch()} />
  const diff = diffDefinitions(detail.data, {
    definition: assistant.definition,
    collection_ids: assistant.collection_ids,
  })

  async function onRestore() {
    try {
      const saved = await restore.mutateAsync({ id: assistant.id, version })
      toast.success(
        t("v{{from}} geri yüklendi; v{{version}} olarak yayında.", { from: version, version: saved.published_version })
      )
      setConfirming(false)
    } catch {
      // hata aşağıda
    }
  }

  return (
    <section className="flex min-w-0 flex-col gap-3 rounded-lg border p-4" aria-labelledby={`surum-${version}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 id={`surum-${version}`} className="flex items-center gap-2 text-sm font-medium">
          <HistoryIcon aria-hidden className="size-4 text-muted-foreground" />
          {t("v{{version}} → şimdiki taslak", { version })}
        </h3>
        <div className="flex flex-wrap items-center gap-2">
          <ExportTemplateButton id={assistant.id} slug={assistant.slug} version={version} />
          {!detail.data.active || assistant.has_unpublished_changes ? (
            confirming ? (
              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  disabled={restore.isPending}
                  onClick={() => setConfirming(false)}
                >
                  {t("Vazgeç")}
                </Button>
                <Button type="button" size="sm" disabled={restore.isPending} onClick={() => void onRestore()}>
                  {restore.isPending ? t("Geri yükleniyor…") : t("Evet, geri yükle")}
                </Button>
              </div>
            ) : (
              <Button type="button" size="sm" variant="outline" onClick={() => setConfirming(true)}>
                <RotateCcwIcon aria-hidden /> {t("Bu sürüme dön")}
              </Button>
            )
          ) : null}
        </div>
      </div>
      {confirming && (
        <p className="text-[13px] text-muted-foreground">
          {t(
            "v{{version}}'in içeriği yeni bir sürüm olarak hemen yayınlanır ve taslak da ona eşitlenir; yayınlanmamış taslak değişiklikleri kaybolur.",
            { version }
          )}
        </p>
      )}
      {restore.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(restore.error)}
        </p>
      )}
      <DiffView diff={diff} />
    </section>
  )
}
