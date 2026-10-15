/** Skill sürümleri: liste, ayrıntı, fark, eski sürüme dönüş. */
import { useState } from "react"
import { HistoryIcon, RotateCcwIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { cn } from "cn"
import { ErrorState } from "@/components/shared/error-state"
import { LineDiffView } from "@/components/shared/line-diff-view"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { formatDateTime } from "@/lib/format"
import { lineDiff } from "@/lib/line-diff"
import type { TenantSkill } from "../../api"
import { useRestoreSkill, useSkillVersion, useSkillVersions } from "../../hooks/use-skills"

type Comparable = { title: string; description: string; body: string; files: Record<string, string> }
export function SkillDiff({ before, after }: { before: Comparable; after: Comparable }) {
  const { t } = useTranslation()
  const added = Object.keys(after.files).filter((p) => !(p in before.files))
  const removed = Object.keys(before.files).filter((p) => !(p in after.files))
  const changed = Object.keys(after.files).filter((p) => p in before.files && before.files[p] !== after.files[p])
  const same =
    before.title === after.title &&
    before.description === after.description &&
    before.body === after.body &&
    !added.length &&
    !removed.length &&
    !changed.length
  if (same) return <p className="text-sm text-muted-foreground">{t("Fark yok.")}</p>
  return (
    <div className="flex flex-col gap-3 text-sm">
      {before.title !== after.title && (
        <p>
          <span className="text-muted-foreground">{t("Ad")}: </span>
          <span className="line-through decoration-destructive/60">{before.title}</span> →{" "}
          <span className="font-medium">{after.title}</span>
        </p>
      )}
      {before.description !== after.description && (
        <LineDiffView label={t("Açıklama")} lines={lineDiff(before.description, after.description)} />
      )}
      {before.body !== after.body && <LineDiffView label={t("Yönerge")} lines={lineDiff(before.body, after.body)} />}
      {(added.length > 0 || removed.length > 0 || changed.length > 0) && (
        <p className="flex flex-wrap items-center gap-1.5">
          <span className="text-muted-foreground">{t("Ek dosyalar")}:</span>
          {added.map((p) => (
            <StatusBadge key={`+${p}`} tone="success">
              + {p}
            </StatusBadge>
          ))}
          {removed.map((p) => (
            <StatusBadge key={`-${p}`} tone="danger">
              − {p}
            </StatusBadge>
          ))}
          {changed.map((p) => (
            <StatusBadge key={`~${p}`} tone="warning">
              ~ {p}
            </StatusBadge>
          ))}
        </p>
      )}
    </div>
  )
}
export function SkillVersions({ skill }: { skill: TenantSkill }) {
  const { t } = useTranslation()
  const versions = useSkillVersions(skill.slug)
  const [selected, setSelected] = useState<number | null>(null)
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs" aria-labelledby="sk-versions">
      <h2 id="sk-versions" className="flex items-center gap-2 text-base font-semibold">
        <HistoryIcon aria-hidden className="size-4 text-muted-foreground" /> {t("Sürümler")}
      </h2>
      {versions.isPending ? (
        <LoadingSkeleton rows={3} />
      ) : versions.isError ? (
        <ErrorState error={versions.error} onRetry={() => void versions.refetch()} />
      ) : versions.data.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          {t("Henüz yayın yok. Her yayın burada bir sürüm olarak kalır; istediğinde eskisine dönersin.")}
        </p>
      ) : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,240px)_minmax(0,1fr)]">
          <ul className="flex flex-col gap-1" aria-label={t("Sürümler")}>
            {versions.data.map((v) => {
              const current =
                (selected ?? versions.data.find((x) => !x.active)?.version ?? versions.data[0].version) === v.version
              return (
                <li key={v.version}>
                  <button
                    type="button"
                    aria-pressed={current}
                    onClick={() => setSelected(v.version)}
                    className={cn(
                      "flex w-full flex-col gap-0.5 rounded-lg border px-3 py-2 text-left text-sm transition-colors hover:bg-muted/50 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
                      current && "border-primary bg-primary/5"
                    )}
                  >
                    <span className="flex items-center gap-2">
                      <span className="font-medium">v{v.version}</span>
                      {v.active && <StatusBadge tone="success">{t("Yayında")}</StatusBadge>}
                      {v.warnings > 0 && (
                        <StatusBadge tone="warning">{t("{{count}} uyarı", { count: v.warnings })}</StatusBadge>
                      )}
                    </span>
                    <span className="line-clamp-2 break-words">{v.note}</span>
                    <span className="text-xs text-muted-foreground">{formatDateTime(v.published_at)}</span>
                  </button>
                </li>
              )
            })}
          </ul>
          <SkillVersionDetail
            key={selected ?? "varsayilan"}
            skill={skill}
            version={selected ?? versions.data.find((x) => !x.active)?.version ?? versions.data[0].version}
          />
        </div>
      )}
    </section>
  )
}
function SkillVersionDetail({ skill, version }: { skill: TenantSkill; version: number }) {
  const { t } = useTranslation()
  const detail = useSkillVersion(skill.slug, version)
  const restore = useRestoreSkill()
  const [confirming, setConfirming] = useState(false)
  if (detail.isPending) return <LoadingSkeleton rows={3} />
  if (detail.isError) return <ErrorState error={detail.error} onRetry={() => void detail.refetch()} />

  async function onRestore() {
    try {
      const saved = await restore.mutateAsync({ slug: skill.slug, version })
      toast.success(
        t("v{{from}} geri yüklendi; v{{version}} olarak yayında.", { from: version, version: saved.published_version })
      )
      setConfirming(false)
    } catch {
      // hata aşağıda
    }
  }

  return (
    <div className="flex min-w-0 flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-medium">{t("v{{version}} → şimdiki taslak", { version })}</h3>
        {(!detail.data.active || skill.has_unpublished_changes) &&
          (confirming ? (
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
          ))}
      </div>
      {confirming && (
        <p className="text-[13px] text-muted-foreground">
          {t(
            "v{{version}} yeni sürüm olarak hemen yayınlanır ve taslak ona eşitlenir; yayınlanmamış değişiklikler kaybolur.",
            {
              version,
            }
          )}
        </p>
      )}
      {restore.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(restore.error)}
        </p>
      )}
      <SkillDiff before={detail.data} after={skill} />
    </div>
  )
}
