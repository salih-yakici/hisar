/** Skill'i kullanan asistanlar ve silme. */
import { Link } from "@tanstack/react-router"
import { FileTextIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import type { TenantSkill } from "@/features/skills/api"
import { useDeleteSkill, useSkillUsage } from "@/features/skills/hooks/use-skills"

export function SkillUsageCard({ skill }: { skill: TenantSkill }) {
  const { t } = useTranslation()
  const usage = useSkillUsage(skill.slug)
  return (
    <section className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-xs" aria-labelledby="sk-usage">
      <h2 id="sk-usage" className="flex items-center gap-2 text-base font-semibold">
        <FileTextIcon aria-hidden className="size-4 text-muted-foreground" /> {t("Kullanan asistanlar")}
      </h2>
      {usage.isPending ? (
        <LoadingSkeleton rows={2} />
      ) : usage.isError ? (
        <ErrorState error={usage.error} onRetry={() => void usage.refetch()} />
      ) : usage.data.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          {skill.published_version == null
            ? t("Yayınlayınca asistan formundaki Yetenekler adımında seçilebilir.")
            : t("Henüz bir asistan bu skill'i seçmedi. Asistanın Yetenekler adımından ekle.")}
        </p>
      ) : (
        <ul className="flex flex-col gap-2 text-sm">
          {usage.data.map((u) => (
            <li key={u.assistant_id} className="flex flex-col gap-0.5">
              <Link
                to="/assistants/$assistantId"
                params={{ assistantId: u.assistant_id }}
                className="font-medium underline-offset-4 hover:underline"
              >
                {u.name}
              </Link>
              <span className="text-xs text-muted-foreground">
                {u.published_skill_version != null
                  ? t("Yayındaki asistan sürümünde v{{version}} kopyası", { version: u.published_skill_version })
                  : t("Yalnızca taslakta seçili")}
                {u.published_skill_version != null &&
                  skill.published_version != null &&
                  u.published_skill_version !== skill.published_version &&
                  " · " + t("asistanı yeniden yayınlayınca v{{version}}'e geçer", { version: skill.published_version })}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
export function DeleteSkillButton({ skill, onDeleted }: { skill: TenantSkill; onDeleted: () => void }) {
  const { t } = useTranslation()
  const remove = useDeleteSkill()
  const usage = useSkillUsage(skill.slug)
  const users = usage.data?.length ?? 0
  const confirm = () =>
    remove.mutateAsync(skill.slug).then(() => {
      toast.success(t("“{{name}}” silindi.", { name: skill.title }))
      onDeleted()
    })
  return (
    <ConfirmDialog
      title={t("“{{name}}” silinsin mi?", { name: skill.title })}
      description={
        users > 0
          ? t(
              "{{count}} asistan bu skill'i kullanıyor. Yayındaki asistanlar kendi kopyalarıyla çalışmayı sürdürür; taslaklarda seçim düşer ve bir sonraki kayıtta kaldırman gerekir.",
              { count: users }
            )
          : t("Skill ve bütün sürümleri silinir. Geri alınamaz.")
      }
      confirmLabel={t("Skill'i sil")}
      pendingLabel={t("Siliniyor…")}
      mutation={remove}
      onConfirm={confirm}
      trigger={
        <Button variant="outline" className="text-destructive hover:text-destructive">
          {t("Sil")}
        </Button>
      }
    >
      {users > 0 && (
        <p role="status" className="rounded-lg border border-warning/30 bg-warning/10 p-3 text-label break-words">
          {t("Etkilenecek asistanlar: {{names}}", { names: (usage.data ?? []).map((u) => u.name).join(", ") })}
        </p>
      )}
    </ConfirmDialog>
  )
}
