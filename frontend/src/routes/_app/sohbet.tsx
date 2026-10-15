import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { ChatHome } from "@/features/conversations/components/chat-home"
import { GENERAL_VALUE } from "@/features/conversations/components/target-picker"
import { useTenant } from "@/features/tenant/hooks/use-tenant"
import { QUESTION_NOTICE } from "@/features/tenant/question-notice"
import { useDocumentTitle } from "@/hooks/use-document-title"

const searchSchema = z.object({
  /** genel | <asistan kimliği> | koleksiyon:<kimlik> */
  ile: z.string().max(60).optional().catch(undefined),
  /** açık konuşma */
  k: z.string().uuid().optional().catch(undefined),
})

export const Route = createFileRoute("/_app/sohbet")({
  validateSearch: searchSchema,
  component: ChatPage,
})

/** Sohbet (ADR-037): herkes için; üyeler girişte buraya düşer. Genel asistan + kurumun asistanları. */
function ChatPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Sohbet"))
  const { ile, k } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const tenant = useTenant()
  const assistants = useAssistants()
  if (tenant.isPending || assistants.isPending) return <LoadingSkeleton rows={4} />
  if (tenant.isError) return <ErrorState error={tenant.error} onRetry={() => void tenant.refetch()} />
  if (assistants.isError) return <ErrorState error={assistants.error} onRetry={() => void assistants.refetch()} />
  const generalEnabled = tenant.data.general_assistant
  // Yalnızca yayındakiler (ADR-043): taslak Sohbet'e çıkmaz
  const list = assistants.data
    .filter((a) => a.published_version != null)
    .map((a) => ({
      id: a.id,
      slug: a.slug,
      name: a.name,
      description: a.description,
      avatar: a.avatar,
      code_exec: !!a.definition.code_exec,
    }))
  const fallback = generalEnabled ? GENERAL_VALUE : list[0]?.id
  if (!fallback && !ile) {
    return (
      <>
        <PageHeader title={t("Sohbet")} />
        <EmptyState
          description={t(
            "Kurumunda şu an kullanılabilir bir asistan yok. Kurum yöneticin genel asistanı açabilir ya da bir asistan oluşturabilir."
          )}
        />
      </>
    )
  }
  // Kapatılmış genel asistan ya da silinmiş asistan bağlantısı: varsayılana düş
  const known =
    ile && (ile === GENERAL_VALUE ? generalEnabled : ile.startsWith("koleksiyon:") || list.some((a) => a.id === ile))
  const value = known ? ile : (fallback ?? GENERAL_VALUE)
  return (
    <div className="flex flex-col gap-4">
      <h1 className="sr-only">{t("Sohbet")}</h1>
      <ChatHome
        value={value}
        conversationId={k ?? null}
        onNavigate={(next) => void navigate({ search: next, replace: !next.k || next.k === k })}
        generalEnabled={generalEnabled}
        assistants={list}
        notice={tenant.data.question_insights ? t(QUESTION_NOTICE) : undefined}
        attachmentMax={tenant.data.limits.chat_attachments_per_message ?? 3}
      />
    </div>
  )
}
