import { useEffect } from "react"
import { Link, createFileRoute, redirect, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { PageHeader } from "@/components/shared/page-header"
import { Button } from "@/components/ui/button"
import { AssistantMode } from "@/features/assistants/components/assistant-mode"
import { useMe } from "@/features/auth/hooks/use-me"
import { loadSessionOwner } from "@/features/auth/session-owner"
import { useTenant } from "@/features/tenant/hooks/use-tenant"
import { QUESTION_NOTICE } from "@/features/tenant/question-notice"
import { rememberSelection, restoreSelection } from "@/lib/chat/last-selection"
import { can } from "@/lib/permissions"
import { useSessionOwner } from "@/lib/session-state"
import { STORAGE_KEYS } from "@/lib/storage"
import { useRunDetailNotice } from "@/lib/tenant-limits/hooks"

// Eski `?mod=` bağlantıları (düz model kipi UX1'de kalktı) şemada olmadığı için yok sayılır
const searchSchema = z.object({
  assistant: z.string().uuid().optional().catch(undefined),
  // Açık konuşma adreste: başka sayfaya gidip dönünce, yenileyince aynı konuşma açılır
  conversation: z.string().uuid().optional().catch(undefined),
})

export const Route = createFileRoute("/_app/playground")({
  validateSearch: searchSchema,
  // Menüden dönünce (adreste seçim yok) son seçilen asistan ve konuşma açılır
  beforeLoad: async ({ search, context }) => {
    const last = restoreSelection(STORAGE_KEYS.playgroundLast, search, await loadSessionOwner(context.queryClient))
    if (last) throw redirect({ to: "/playground", search: last, replace: true })
  },
  component: PlaygroundPage,
})

/** Playground (docs/10, 1.10.5): yayındaki asistanı kaydetmeden ayarla (model, yaratıcılık, bilgi tabanı), dene, kodunu al. */
function PlaygroundPage() {
  const { t } = useTranslation()
  const { assistant, conversation } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const me = useMe()
  const canManage = can(me, "studio.assistants.manage")
  const tenant = useTenant()
  const runDetailNotice = useRunDetailNotice()
  const sessionOwner = useSessionOwner()
  useEffect(
    () => rememberSelection(STORAGE_KEYS.playgroundLast, { assistant, conversation }, sessionOwner),
    [assistant, conversation, sessionOwner]
  )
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
              <Link to="/chat">{t("Sohbete git")}</Link>
            </Button>
          }
        />
      </>
    )
  }
  return (
    <>
      <PageHeader title={t("Playground")} description={t("Asistanlarını dene; ayarla, karşılaştır, kodunu al.")} />
      <AssistantMode
        assistantId={assistant}
        conversationId={conversation}
        canManage={canManage}
        onSelect={(id) => navigate({ search: { assistant: id }, replace: true })}
        onConversation={(id) => navigate({ search: (s) => ({ ...s, conversation: id ?? undefined }), replace: true })}
        chatNotices={[tenant.data?.question_insights ? t(QUESTION_NOTICE) : undefined, runDetailNotice].filter(
          (n): n is string => !!n
        )}
        attachmentMax={tenant.data?.limits.chat_attachments_per_message ?? 3}
        voiceRetentionDays={tenant.data?.limits.voice_call_retention_days ?? 30}
      />
    </>
  )
}
