/** Skill yaşam döngüsü: durum şeridi, yayın penceresi (dört göz ADR-052), istem enjeksiyonu uyarıları. */
import { useId, useState } from "react"
import { AlertTriangleIcon, RocketIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import type { ScanWarning, TenantSkill } from "@/features/skills/api"
import { usePublishSkill, useSkillScan, useSkillVersion } from "@/features/skills/hooks/use-skills"
import { SkillDiff } from "@/features/skills/components/skill-editor/versions-parts"
import { InlineError } from "@/components/shared/inline-error"
import { PUBLISH_NOTE_MAX } from "@/lib/publish"
import { scanWarningOutRuleValues } from "@/lib/api-types.gen"
import { enumMap } from "@/lib/enum-map"

// --- yaşam döngüsü --------------------------------------------------------------------------------------------
export function SkillLifecycleStrip({ skill, formDirty }: { skill: TenantSkill; formDirty: boolean }) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const published = skill.published_version != null
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl border bg-card px-4 py-3 shadow-xs">
      <RocketIcon aria-hidden className="size-4 text-muted-foreground" />
      <span className="text-sm font-medium">
        {published ? t("Yayında: v{{version}}", { version: skill.published_version }) : t("Yayınlanmadı")}
      </span>
      {!published ? (
        <StatusBadge tone="warning">{t("Asistanlara seçilemez")}</StatusBadge>
      ) : (
        skill.has_unpublished_changes && <StatusBadge tone="warning">{t("Yayınlanmamış değişiklik var")}</StatusBadge>
      )}
      <div className="ml-auto flex items-center gap-3">
        {formDirty && (
          <span className="text-label text-muted-foreground">{t("Yayınlamak için önce taslağı kaydet.")}</span>
        )}
        <Button
          type="button"
          size="sm"
          disabled={formDirty || !skill.has_unpublished_changes}
          onClick={() => setOpen(true)}
        >
          <RocketIcon aria-hidden /> {t("Yayınla")}
        </Button>
      </div>
      <PublishSkillDialog skill={skill} open={open} onOpenChange={setOpen} />
    </div>
  )
}
function PublishSkillDialog({
  skill,
  open,
  onOpenChange,
}: {
  skill: TenantSkill
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { t } = useTranslation()
  const publish = usePublishSkill()
  const scan = useSkillScan(skill.slug, open)
  const previous = useSkillVersion(skill.slug, open ? (skill.published_version ?? null) : null)
  const [note, setNote] = useState("")
  const noteId = useId()

  function onPublish() {
    publish.mutate(
      { slug: skill.slug, note: note.trim() },
      {
        onSuccess: (saved) => {
          if (isPendingApproval(saved)) {
            toast.info(pendingApprovalMessage())
            setNote("")
            onOpenChange(false)
            return
          }
          toast.success(
            t("“{{name}}” v{{version}} yayında. Bu skill'i kullanan asistanlar yeniden yayınlanınca bu sürüme geçer.", {
              name: saved.title,
              version: saved.published_version,
            })
          )
          setNote("")
          onOpenChange(false)
        },
      }
    )
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (publish.isPending) return
        onOpenChange(next)
        if (!next) publish.reset()
      }}
    >
      <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{t("Skill'i yayınla")}</DialogTitle>
          <DialogDescription>
            {t(
              "Yayınlanan sürüm asistan formunda seçilebilir. Bu skill'i kullanan, yayındaki asistanlar kendi kopyalarıyla çalışmayı sürdürür; yeniden yayınlanınca yeni sürüme geçer."
            )}
          </DialogDescription>
        </DialogHeader>

        {scan.isPending ? (
          <LoadingSkeleton rows={2} />
        ) : scan.isError ? (
          <ErrorState error={scan.error} onRetry={() => void scan.refetch()} />
        ) : (
          <ScanWarnings warnings={scan.data} />
        )}

        {skill.published_version != null && (
          <section className="flex flex-col gap-2 text-sm">
            <h3 className="font-medium">{t("Yayındaki sürüme göre değişenler")}</h3>
            {previous.isPending ? (
              <LoadingSkeleton rows={2} />
            ) : previous.isError ? (
              <ErrorState error={previous.error} onRetry={() => void previous.refetch()} />
            ) : (
              <SkillDiff
                before={{ ...previous.data, files: previous.data.files }}
                after={{ ...skill, files: skill.files }}
              />
            )}
          </section>
        )}

        <div className="flex flex-col gap-1.5">
          <Label htmlFor={noteId}>{t("Sürüm notu")}</Label>
          <Textarea
            id={noteId}
            rows={2}
            maxLength={PUBLISH_NOTE_MAX}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder={t("ör. Durum adları için statusCategory kuralı eklendi.")}
          />
        </div>
        {publish.isError && <InlineError error={publish.error} />}
        <DialogFooter>
          <Button type="button" variant="ghost" disabled={publish.isPending} onClick={() => onOpenChange(false)}>
            {t("Vazgeç")}
          </Button>
          <Button type="button" disabled={publish.isPending || !note.trim()} onClick={() => void onPublish()}>
            <RocketIcon aria-hidden /> {publish.isPending ? t("Yayınlanıyor…") : t("Yayınla")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
function ScanWarnings({ warnings }: { warnings: ScanWarning[] }) {
  const { t } = useTranslation()
  const labels = enumMap(scanWarningOutRuleValues)<string>({
    override: t("Önceki talimatları geçersiz kılmaya çalışan ifade"),
    role: t("Asistanın rolünü değiştirmeye ya da talimatını açığa çıkarmaya yönelik ifade"),
    tools: t("Onay ya da kullanıcı bilgisi olmadan işlem yaptırmaya yönelik ifade"),
    secret: t("Parola, anahtar ya da belirteç gibi görünen değer"),
    url: t("Dış adres"),
    hidden: t("Görünmeyen karakter"),
  })
  if (warnings.length === 0) {
    return (
      <p className="rounded-lg border bg-muted/30 p-3 text-sm text-muted-foreground">
        {t("İstem enjeksiyonu taramasında uyarı yok.")}
      </p>
    )
  }
  return (
    <section className="flex flex-col gap-2 rounded-lg border border-warning/30 bg-warning/10 p-3 text-sm">
      <p className="flex items-center gap-2 font-medium">
        <AlertTriangleIcon aria-hidden className="size-4 text-warning" />
        {t("{{count}} uyarı: içeriği gözden geçir. Yayın engellenmez; karar senin.", { count: warnings.length })}
      </p>
      <ul className="flex flex-col gap-1.5">
        {warnings.map((w, i) => (
          <li key={i} className="flex flex-col">
            <span>
              {labels[w.rule]} · <code className="text-xs">{w.where}</code>
            </span>
            <span className="text-xs break-words text-muted-foreground">“{w.excerpt}”</span>
          </li>
        ))}
      </ul>
    </section>
  )
}
