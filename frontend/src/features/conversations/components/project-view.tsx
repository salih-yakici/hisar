import { useRef, useState } from "react"
import type { ReactNode, Ref } from "react"
import { cn } from "cn"

import type { ChatPrompts, ComposerHandle } from "@/components/shared/chat/conversation-types"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { useIsMobile } from "@/hooks/use-mobile"
import { ApiError } from "@/lib/api-error"
import type { Conversation } from "@/lib/chat/api"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
import type { ProjectPrompt } from "../api"
import { useProjectPrompts } from "../hooks/use-project-prompts"
import { useProject, useProjectConversations } from "../hooks/use-projects"
import { rightsOf } from "../project-access"
import {
  InstructionsCard,
  ProjectChats,
  ProjectChip,
  ProjectHeader,
  ProjectNotFound,
  ProjectsOff,
  ProjectTag,
} from "./project-parts"
import { ProjectDeleteDialog } from "./project-delete-dialog"
import { ProjectFormDialog } from "./project-form-dialog"
import { ProjectLeaveDialog } from "./project-leave-dialog"
import { PromptDeleteDialog } from "./prompt-delete-dialog"
import { PromptFormDialog } from "./prompt-form-dialog"
import { PromptsCard, type PromptsCardHandle } from "./prompts-card"
import { ShareDialog } from "./share-dialog"

/** Projede sohbetin yuvaları: başlık bölümü boş sohbette (karşılama yerinde), sohbet listesi yazma alanının altında. */
export interface ProjectChatSlots {
  key: string
  projectId: string
  welcome: ReactNode
  afterComposer: ReactNode
  tools: ReactNode
  onSend: () => void
  /** Hazır prompt'lar "+" menüsünde (PPY); proje sohbetinde de */
  prompts?: ChatPrompts
  /** Sayfadaki listeden seçilen prompt yazma alanına buradan gelir */
  composerRef: Ref<ComposerHandle>
}

/** Sayfanın kendi pencereleri; aynı anda biri açık */
type PageDialog = "share" | "edit" | "delete" | "leave"

/** Prompt diyaloğu: `prompt` kapanırken de durur, kapanış sırasında başlık değişmez */
interface PromptDialog {
  open: boolean
  prompt?: ProjectPrompt
}

/**
 * Proje sayfası ve proje sohbeti (KPA maketi): boşta başlık (ad, kimler görüyor, yetkine göre düğmeler), yazma
 * alanı, projedeki sohbetlerin, hazır prompt'lar (PPY) ve talimat kartı; ilk iletiyle (ya da açılan proje sohbetinde)
 * yalnızca yazışma ve proje çipi.
 * Sohbet bileşeni iki hâlde de ağaçta aynı yerde kalır: ilk cevap akarken konuşma kimliği adrese yazılınca yeniden
 * kurulmaz. Sohbet çağırandan (`chat`; `ProjectHome` genel sohbetin ayarlarıyla kurar).
 */
export function ProjectView({
  projectId,
  conversationId,
  canShareOrg,
  lost,
  chat,
  onOpenConversation,
  onAll,
  onLeft,
  onHome,
}: {
  projectId: string
  conversationId: string | null
  /** Projeyi bütün kuruma açma izni (rotadan) */
  canShareOrg: boolean
  /** Açık sohbetin projesine erişim kalktı: proje adı ve prompt'ları gösterilmez */
  lost: boolean
  chat: (slots: ProjectChatSlots) => ReactNode
  onOpenConversation: (c: Conversation) => void
  /** Tüm projeler (silindikten sonra ve 404'te) */
  onAll: () => void
  /** Projeden ayrıldı: Benimle paylaşılanlar */
  onLeft: () => void
  /** Genel sohbet (403'te) */
  onHome: () => void
}) {
  const limits = useTenantLimits()
  const narrow = useIsMobile()
  const project = useProject(projectId, true)
  const chats = useProjectConversations(projectId, conversationId === null)
  const prompts = useProjectPrompts(projectId, project.data !== undefined)
  const composer = useRef<ComposerHandle>(null)
  const promptList = useRef<PromptsCardHandle>(null)
  const [dialog, setDialog] = useState<PageDialog | null>(null)
  const toggle = (name: PageDialog) => (open: boolean) => setDialog(open ? name : null)
  const [promptForm, setPromptForm] = useState<PromptDialog>({ open: false })
  const [promptRemoval, setPromptRemoval] = useState<PromptDialog>({ open: false })
  // İlk ileti gönderildi: başlık ve talimat kartı kalkar. Yeni sohbete (adreste konuşma yok) dönünce sıfırlanır.
  const [sent, setSent] = useState(false)
  const [seen, setSeen] = useState(conversationId)
  if (seen !== conversationId) {
    setSeen(conversationId)
    if (conversationId === null) setSent(false)
  }

  const p = project.data
  const started = sent || conversationId !== null
  const code = project.error instanceof ApiError ? project.error.code : null
  // Veri bir kez geldiyse arka plandaki yenileme hatası ekranı sökmez: süren sohbet ve yazılan form durur. Proje artık
  // yoksa, ikisi de açık değilken "Proje bulunamadı"ya geçilir
  const busy = started || dialog !== null || promptForm.open
  if (!p || (!busy && code === "project_not_found")) {
    if (!project.isError) return <LoadingSkeleton rows={4} />
    if (code === "project_not_found") return <ProjectNotFound onBack={onAll} />
    if (code === "projects_disabled") return <ProjectsOff onBack={onHome} />
    return <ErrorState error={project.error} onRetry={() => void project.refetch()} />
  }
  const rights = rightsOf(p)
  const sharingOn = limits.project_shares_max > 0
  const retryPrompts = () => void prompts.refetch()
  const promptsCard = (
    <PromptsCard
      ref={promptList}
      prompts={prompts.data}
      error={prompts.error}
      onRetry={retryPrompts}
      max={limits.project_prompts_max}
      editable={rights.edit}
      onPick={(body) => composer.current?.insert(body)}
      onAdd={() => setPromptForm({ open: true })}
      onEdit={(prompt) => setPromptForm({ open: true, prompt })}
      onDelete={(prompt) => setPromptRemoval({ open: true, prompt })}
    />
  )
  return (
    <div className={cn("flex min-h-0 flex-1 flex-col gap-5", !started && "mx-auto w-full max-w-5xl py-2")}>
      {started ? (
        !lost && <ProjectTag name={p.name} />
      ) : (
        <ProjectHeader
          project={p}
          onShare={sharingOn ? () => setDialog("share") : undefined}
          onEdit={() => setDialog("edit")}
          onDelete={() => setDialog("delete")}
          onLeave={() => setDialog("leave")}
        />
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
                  own={rights.owner}
                  conversations={chats.data}
                  loading={chats.isPending}
                  error={chats.error}
                  onRetry={() => void chats.refetch()}
                  onOpen={onOpenConversation}
                />
              </div>
            ),
            tools: <ProjectChip name={lost ? null : p.name} />,
            onSend: () => setSent(true),
            prompts: lost ? undefined : { items: prompts.data, error: prompts.error, onRetry: retryPrompts },
            composerRef: composer,
          })}
        </div>
        {!started && (
          <div className="flex min-w-0 flex-[1_1_18rem] flex-col gap-4">
            {!narrow && promptsCard}
            <InstructionsCard project={p} max={limits.project_instructions_chars} onEdit={() => setDialog("edit")} />
          </div>
        )}
      </div>
      <ProjectFormDialog open={dialog === "edit"} onOpenChange={toggle("edit")} project={p} />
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
      {rights.owner && sharingOn && (
        <ShareDialog project={p} canShareOrg={canShareOrg} open={dialog === "share"} onOpenChange={toggle("share")} />
      )}
      <ProjectDeleteDialog
        project={p}
        prompts={prompts.data?.length}
        open={dialog === "delete"}
        onOpenChange={toggle("delete")}
        onDeleted={onAll}
      />
      <ProjectLeaveDialog project={p} open={dialog === "leave"} onOpenChange={toggle("leave")} onLeft={onLeft} />
    </div>
  )
}
