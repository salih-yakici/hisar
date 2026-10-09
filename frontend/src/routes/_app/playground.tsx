import { Link, createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { Playground } from "@/features/assistants/components/playground"
import { useMe } from "@/features/auth/hooks/use-me"
import { useTenant } from "@/features/tenant/hooks/use-tenant"
import { QUESTION_NOTICE } from "@/features/tenant/question-notice"

const searchSchema = z.object({
  mod: z.enum(["asistan", "model"]).optional().catch(undefined),
  asistan: z.string().uuid().optional().catch(undefined),
})

export const Route = createFileRoute("/_app/playground")({
  validateSearch: searchSchema,
  component: PlaygroundPage,
})

function PlaygroundPage() {
  const { t } = useTranslation()
  const { mod = "asistan", asistan } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const me = useMe()
  const canManage = me.role === "owner" || me.role === "admin"
  const tenant = useTenant()
  if (!canManage) {
    // Playground yöneticinin test aracı (ADR-037); çalışanın sohbeti Sohbet ekranında
    return (
      <>
        <PageHeader title={t("Playground")} />
        <EmptyState
          description={t(
            "Playground kurum yöneticilerinin test aracıdır. Asistanlarla ve genel asistanla Sohbet'te konuşabilirsin."
          )}
          action={
            <Button asChild>
              <Link to="/sohbet">{t("Sohbete git")}</Link>
            </Button>
          }
        />
      </>
    )
  }
  return (
    <>
      <PageHeader
        title={t("Playground")}
        description={t("Asistanlarını ve modelleri dene; ayarla, karşılaştır, kodunu al.")}
      />
      <Playground
        mode={mod}
        assistantId={asistan}
        canManage={canManage}
        onChange={(next) => navigate({ search: next, replace: true })}
        chatNotice={tenant.data?.question_insights ? t(QUESTION_NOTICE) : undefined}
      />
    </>
  )
}
