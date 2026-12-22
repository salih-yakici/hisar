import { createFileRoute, useNavigate } from "@tanstack/react-router"
import { useTranslation } from "react-i18next"
import { z } from "zod"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { PageHeader } from "@/components/shared/page-header"
import { useAssistants } from "@/features/assistants/hooks/use-assistants"
import { ChatHome } from "@/features/conversations/components/chat-home"
import { GENERAL_VALUE } from "@/features/conversations/target"
import { useGeneralAssistant, useTenant } from "@/features/tenant/hooks/use-tenant"
import { generalCapabilities } from "@/features/tenant/schemas"
import { QUESTION_NOTICE } from "@/features/tenant/question-notice"
import { useDocumentTitle } from "@/hooks/use-document-title"
import { useChatSpeech } from "./-chat/use-chat-speech"

const searchSchema = z.object({
  /** genel | <asistan kimliği> | collection:<kimlik> */
  assistant: z.string().max(60).optional().catch(undefined),
  /** açık konuşma */
  conversation: z.string().uuid().optional().catch(undefined),
  /** kişisel proje (KPA): sayfası ya da (konuşmayla) sohbeti */
  project: z.string().uuid().optional().catch(undefined),
  /** "Tüm projeler" */
  view: z.enum(["projects"]).optional().catch(undefined),
})

export const Route = createFileRoute("/_app/chat")({
  validateSearch: searchSchema,
  component: ChatPage,
})

/** Sohbet (ADR-037): herkes için; üyeler girişte buraya düşer. Genel asistan + kurumun asistanları. */
function ChatPage() {
  const { t } = useTranslation()
  useDocumentTitle(t("Sohbet"))
  const { assistant, conversation, project, view } = Route.useSearch()
  const navigate = useNavigate({ from: Route.fullPath })
  const tenant = useTenant()
  const assistants = useAssistants()
  // Genel sohbet yetenekleri (GY): okunamazsa ek düğmesi yok (güvenli varsayılan; sunucu da reddeder)
  const general = useGeneralAssistant()
  const speech = useChatSpeech(general.data?.voice_call === true)
  if (tenant.isPending || assistants.isPending || general.isPending) return <LoadingSkeleton rows={4} />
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
      code_exec: a.code_exec,
      voice: a.voice,
      example_questions: a.example_questions,
      image_input: a.image_input,
    }))
  const fallback = generalEnabled ? GENERAL_VALUE : list[0]?.id
  if (!fallback && !assistant) {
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
    assistant &&
    (assistant === GENERAL_VALUE
      ? generalEnabled
      : assistant.startsWith("collection:") || list.some((a) => a.id === assistant))
  const value = known ? assistant : (fallback ?? GENERAL_VALUE)
  return (
    <div className="flex flex-col gap-4">
      <h1 className="sr-only">{t("Sohbet")}</h1>
      <ChatHome
        value={value}
        conversationId={conversation ?? null}
        projectId={project ?? null}
        view={view ?? null}
        onNavigate={(next) =>
          void navigate({
            search: next,
            // Hedef seçimi adresi değiştirir; konuşma, proje ve "Tüm projeler" geri tuşuyla dönülebilir
            replace: (!next.conversation && !next.project && !next.view) || next.conversation === conversation,
          })
        }
        generalEnabled={generalEnabled}
        general={
          general.data ? { ...generalCapabilities(general.data), image_input: !!general.data.image_input } : undefined
        }
        assistants={list}
        notice={tenant.data.question_insights ? t(QUESTION_NOTICE) : undefined}
        attachmentMax={tenant.data.limits.chat_attachments_per_message ?? 3}
        startVoice={speech.startVoice}
        startGeneralVoice={speech.startGeneralVoice}
        dictation={speech.dictation}
        voiceRetentionDays={tenant.data.limits.voice_call_retention_days ?? 30}
        // Kurum anahtarı (GR); kısıt gelmezse kapalı sayılır (sunucu da reddeder)
        imageInput={tenant.data.limits.image_input_allowed === 1}
      />
    </div>
  )
}
