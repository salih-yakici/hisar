import { Link, createFileRoute, useNavigate } from "@tanstack/react-router"
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { useMe } from "@/features/auth/hooks/use-me"
import { SkillsPanel } from "@/features/skills/components/skills-panel"

const searchSchema = z.object({ sekme: z.enum(["kurum", "platform"]).optional().catch(undefined) })

export const Route = createFileRoute("/_app/skiller/")({
  validateSearch: searchSchema,
  component: SkillsPage,
})

function SkillsPage() {
  const { t } = useTranslation()
  const { sekme = "kurum" } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={t("Skill'ler")}
        description={t(
          "Asistanların bir işi nasıl yapacağını anlatan yönergeler. Platformun hazır skill'lerini kullan ya da kurumuna özel skill yaz."
        )}
        actions={
          canManage ? (
            <Button asChild>
              <Link to="/skiller/yeni">
                <PlusIcon aria-hidden /> {t("Yeni skill")}
              </Link>
            </Button>
          ) : undefined
        }
      />
      {canManage ? (
        <SkillsPanel tab={sekme} onTab={(tab) => navigate({ search: { sekme: tab }, replace: true })} />
      ) : (
        <EmptyState description={t("Skill'leri kurum yöneticisi yönetir.")} />
      )}
    </div>
  )
}
