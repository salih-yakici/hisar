import { Link, createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { useMe } from "@/features/auth/hooks/use-me"
import { SkillEditor } from "@/features/skills/components/skill-editor"
import { useTenantSkill } from "@/features/skills/hooks/use-skills"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { ApiError } from "@/lib/api-error"
import { can } from "@/lib/permissions"

export const Route = createFileRoute("/_app/skills/$slug")({ component: SkillPage })

function SkillPage() {
  const { t } = useTranslation()
  const { slug } = Route.useParams()
  const me = useMe()
  const manager = can(me, "studio.skills.manage")
  const skill = useTenantSkill(slug)
  useDocumentTitle(skill.data?.title ?? t("Skill"))
  if (!manager) return <EmptyState description={t("Skill'leri kurum yöneticisi yönetir.")} />
  if (skill.isPending) return <LoadingSkeleton rows={6} />
  if (skill.isError) {
    if (skill.error instanceof ApiError && skill.error.status === 404) {
      return (
        <EmptyState
          description={t("Bu skill bulunamadı: silinmiş olabilir.")}
          action={
            <Button asChild variant="outline">
              <Link to="/skills">{t("Skill'lere dön")}</Link>
            </Button>
          }
        />
      )
    }
    return <ErrorState error={skill.error} onRetry={() => void skill.refetch()} />
  }
  // Kayıt değişince (yayın, geri dönüş) form yeni değerlerle kurulur
  return (
    <SkillEditor
      key={`${skill.data.slug}:${skill.data.changed_at}:${skill.data.published_version}`}
      skill={skill.data}
    />
  )
}
