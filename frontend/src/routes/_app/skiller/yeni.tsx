import { createFileRoute } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { useMe } from "@/features/auth/hooks/use-me"
import { SkillEditor } from "@/features/skills/components/skill-editor"
import { useDocumentTitle } from "@/hooks/use-document-title"

export const Route = createFileRoute("/_app/skiller/yeni")({ component: NewSkillPage })

function NewSkillPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Yeni skill"))
  const me = useMe()
  if (me.role !== "owner" && me.role !== "admin")
    return <EmptyState description={t("Skill'leri kurum yöneticisi yönetir.")} />
  return <SkillEditor />
}
