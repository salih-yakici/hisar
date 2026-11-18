import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { useMe } from "@/features/auth/hooks/use-me"
import { SkillEditor } from "@/features/skills/components/skill-editor"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { can } from "@/lib/permissions"

export const Route = createFileRoute("/_app/skills/new")({ component: NewSkillPage })

function NewSkillPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Yeni skill"))
  const me = useMe()
  if (!can(me, "studio.skills.manage")) return <EmptyState description={t("Skill'leri kurum yöneticisi yönetir.")} />
  return <SkillEditor />
}
