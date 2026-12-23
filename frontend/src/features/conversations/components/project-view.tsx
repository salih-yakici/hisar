import { useRef, useState } from "react"
import type { ReactNode, Ref } from "react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import type { ChatPrompts, ComposerHandle } from "@/components/shared/chat/conversation-types"
import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { useIsMobile } from "@/hooks/use-mobile"
import { ApiError } from "@/lib/api-error"
import type { Conversation } from "@/lib/chat/api"
import { formatNumber } from "@/lib/format"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import type { ProjectPrompt } from "../api"
import { useProjectPrompts } from "../hooks/use-project-prompts"
import { useDeleteProject, useProject, useProjectConversations } from "../hooks/use-projects"
import {
  InstructionsCard,
  ProjectChats,
  ProjectChip,
  ProjectHeader,
  ProjectNotFound,
  ProjectsOff,
  ProjectTag,
} from "./project-parts"
import { ProjectFormDialog } from "./project-form-dialog"
import { PromptDeleteDialog } from "./prompt-delete-dialog"
import { PromptFormDialog } from "./prompt-form-dialog"
import { PromptsCard, type PromptsCardHandle } from "./prompts-card"

/** Projede sohbetin yuvaları: başlık bölümü boş sohbette (karşılama yerinde), sohbet listesi yazma alanının altında. */
export interface ProjectChatSlots {
  key: string
  projectId: string
  welcome: ReactNode
  afterComposer: ReactNode
  tools: ReactNode
  onSend: () => void
  /** Hazır prompt'lar "+" menüsünde (PPY); proje sohbetinde de */
  prompts: ChatPrompts
  /** Sayfadaki listeden seçilen prompt yazma alanına buradan gelir */
  composerRef: Ref<ComposerHandle>
}

/** Prompt diyaloğu: `prompt` kapanırken de durur, kapanış sırasında başlık değişmez */
interface PromptDialog {
  open: boolean
  prompt?: ProjectPrompt
}

/**
 * Proje sayfası ve proje sohbeti (KPA maketi): boşta başlık (ad, "Yalnızca sen görürsün", Düzenle / Sil), yazma alanı,
 * projenin sohbetleri, hazır prompt'lar (PPY) ve talimat kartı; ilk iletiyle (ya da açılan proje sohbetinde) yalnızca
 * yazışma ve proje çipi.
 * Sohbet bileşeni iki hâlde de ağaçta aynı yerde kalır: ilk cevap akarken konuşma kimliği adrese yazılınca yeniden
 * kurulmaz. Sohbet çağırandan (`chat`; `ProjectHome` genel sohbetin ayarlarıyla kurar).
 */
export function ProjectView({
  projectId,
  conversationId,
  chat,
  onOpenConversation,
  onAll,
  onHome,
}: {
  projectId: string
  conversationId: string | null
  chat: (slots: ProjectChatSlots) => ReactNode
  onOpenConversation: (c: Conversation) => void
  /** Tüm projeler (silindikten sonra ve 404'te) */
  onAll: () => void
  /** Genel sohbet (403'te) */
  onHome: () => void
}) {
  const { t } = useTranslation()
  const limits = useTenantLimits()
  const narrow = useIsMobile()
  const project = useProject(projectId, true)
  const chats = useProjectConversations(projectId, conversationId === null)
  const prompts = useProjectPrompts(projectId, project.data !== undefined)
  const composer = useRef<ComposerHandle>(null)
  const promptList = useRef<PromptsCardHandle>(null)
  const remove = useDeleteProject()
  const [editing, setEditing] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [promptForm, setPromptForm] = useState<PromptDialog>({ open: false })
  const [promptRemoval, setPromptRemoval] = useState<PromptDialog>({ open: false })
  // İlk ileti gönderildi: başlık ve talimat kartı kalkar. Yeni sohbete (adreste konuşma yok) dönünce sıfırlanır.
  const [sent, setSent] = useState(false)
  const [seen, setSeen] = useState(conversationId)
  if (seen !== conversationId) {
    setSeen(conversationId)
    if (conversationId === null) setSent(false)
  }

  // Veri bir kez geldiyse arka plandaki yenileme hatası ekranı (ve süren sohbeti) sökmez
  const p = project.data
  if (!p) {
    if (!project.isError) return <LoadingSkeleton rows={4} />
    const code = project.error instanceof ApiError ? project.error.code : null
    if (code === "project_not_found") return <ProjectNotFound onBack={onAll} />
    if (code === "projects_disabled") return <ProjectsOff onBack={onHome} />
    return <ErrorState error={project.error} onRetry={() => void project.refetch()} />
  }
  const started = sent || conversationId !== null
  const n = p.conversation_count
  const retryPrompts = () => void prompts.refetch()
  const promptsCard = (
    <PromptsCard
      ref={promptList}
      prompts={prompts.data}
      error={prompts.error}
      onRetry={retryPrompts}
      max={limits.project_prompts_max}
      onPick={(body) => composer.current?.insert(body)}
      onAdd={() => setPromptForm({ open: true })}
      onEdit={(prompt) => setPromptForm({ open: true, prompt })}
      onDelete={(prompt) => setPromptRemoval({ open: true, prompt })}
    />
  )
  return (
    <div className={cn("flex min-h-0 flex-1 flex-col gap-5", !started && "mx-auto w-full max-w-5xl py-2")}>
      {started ? (
        <ProjectTag name={p.name} />
      ) : (
        <ProjectHeader project={p} onEdit={() => setEditing(true)} onDelete={() => setDeleting(true)} />
      )}
      <div className={cn("flex min-h-0 flex-1 flex-col", !started && "flex-row flex-wrap items-start gap-6")}>
        <div className={cn("flex min-h-0 min-w-0 flex-1 flex-col", !started && "grow-[999] basis-[30rem]")}>
          {chat({
            key: `project:${p.id}`,
            projectId: p.id,
            welcome: null,
            afterComposer: (
              <div className="flex w-full flex-col gap-5">
                {/* Dar ekranda yazma alanının hemen altında, geniş ekranda yan sütunda */}
                {narrow && promptsCard}
                <ProjectChats
                  conversations={chats.data}
                  loading={chats.isPending}
                  error={chats.error}
                  onRetry={() => void chats.refetch()}
                  onOpen={onOpenConversation}
                />
              </div>
            ),
            tools: <ProjectChip name={p.name} />,
            onSend: () => setSent(true),
            prompts: { items: prompts.data, error: prompts.error, onRetry: retryPrompts },
            composerRef: composer,
          })}
        </div>
        {!started && (
          <div className="flex min-w-0 flex-[1_1_18rem] flex-col gap-4">
            {!narrow && promptsCard}
            <InstructionsCard project={p} max={limits.project_instructions_chars} onEdit={() => setEditing(true)} />
          </div>
        )}
      </div>
      <ProjectFormDialog open={editing} onOpenChange={setEditing} project={p} />
      <PromptFormDialog
        {...promptForm}
        projectId={p.id}
        onOpenChange={(open) => setPromptForm((d) => ({ ...d, open }))}
      />
      <PromptDeleteDialog
        card={promptList}
        projectId={p.id}
        prompt={promptRemoval.prompt}
        open={promptRemoval.open}
        onOpenChange={(open) => setPromptRemoval((d) => ({ ...d, open }))}
      />
      <ConfirmDialog
        open={deleting}
        onOpenChange={setDeleting}
        title={t("“{{name}}” silinsin mi?", { name: p.name })}
        description={
          n
            ? t(
                "Proje, talimatı, hazır prompt'ları ve içindeki {{n}} sohbet kalıcı olarak silinir. Bu işlem geri alınamaz.",
                {
                  n: formatNumber(n),
                }
              )
            : t(
                "Proje, talimatı ve hazır prompt'ları kalıcı olarak silinir. İçinde sohbet yok. Bu işlem geri alınamaz."
              )
        }
        confirmLabel={n ? t("Projeyi ve {{n}} sohbeti sil", { n: formatNumber(n) }) : t("Projeyi sil")}
        pendingLabel={t("Siliniyor…")}
        onConfirm={() =>
          remove.mutateAsync(p.id).then(() => {
            toast.success(
              n
                ? t("“{{name}}” ve {{n}} sohbeti silindi.", { name: p.name, n: formatNumber(n) })
                : t("“{{name}}” silindi.", { name: p.name })
            )
            onAll()
          })
        }
      />
    </div>
  )
}
