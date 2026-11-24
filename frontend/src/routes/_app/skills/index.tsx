import { Link, createFileRoute, useNavigate } from "@tanstack/react-router"
import { PlusIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { useMe } from "@/features/auth/hooks/use-me"
import { SkillsPanel, type SkillsQuery } from "@/features/skills/components/skills-panel"
import { skillKindValues, skillOutSourceValues } from "@/lib/api-types.gen"
import { can } from "@/lib/permissions"

// Arama ve süzgeç adreste (paylaşılabilir, geri tuşu çalışır); eski `?tab=` bağlantıları kaynağa çevrilir
const searchSchema = z.object({
  q: z.string().max(100).optional().catch(undefined),
  source: z
    .enum([...skillOutSourceValues, "all"])
    .optional()
    .catch(undefined),
  kind: z.enum(skillKindValues).optional().catch(undefined),
  category: z.string().max(60).optional().catch(undefined),
  tab: z.enum(skillOutSourceValues).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/skills/")({
  validateSearch: searchSchema,
  component: SkillsPage,
})

function SkillsPage() {
  const { t } = useTranslation()
  const search = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const me = useMe()
  const canManage = can(me, "studio.skills.manage")
  const query: SkillsQuery = {
    q: search.q ?? "",
    source: search.source ?? search.tab ?? "platform",
    kind: search.kind ?? "",
    category: search.category ?? "",
  }
  const onQuery = (next: Partial<SkillsQuery>) => {
    const merged = { ...query, ...next }
    void navigate({
      search: {
        q: merged.q || undefined,
        source: merged.source === "platform" ? undefined : merged.source,
        kind: merged.kind === "task" || merged.kind === "format" ? merged.kind : undefined,
        // Kaynak değişince başka kaynağın kategorisi kalmasın
        category: next.source ? undefined : merged.category || undefined,
      },
      replace: true,
    })
  }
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
              <Link to="/skills/new">
                <PlusIcon aria-hidden /> {t("Kendi skill'ini yaz")}
              </Link>
            </Button>
          ) : undefined
        }
      />
      {canManage ? (
        <SkillsPanel query={query} onQuery={onQuery} />
      ) : (
        <EmptyState description={t("Skill'leri kurum yöneticisi yönetir.")} />
      )}
    </div>
  )
}
