import { useState } from "react"
import type { ReactNode } from "react"
import { cn } from "cn"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { ApiError } from "@/lib/api-error"
import type { Conversation } from "@/lib/chat/api"
import { formatNumber } from "@/lib/format"
import { useTenantLimits } from "@/lib/tenant-limits/hooks"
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

/** Projede sohbetin yuvaları: başlık bölümü boş sohbette (karşılama yerinde), sohbet listesi yazma alanının altında. */
export interface ProjectChatSlots {
  key: string
  projectId: string
  welcome: ReactNode
  afterComposer: ReactNode
  tools: ReactNode
  onSend: () => void
}

/**
 * Proje sayfası ve proje sohbeti (KPA maketi): boşta başlık (ad, "Yalnızca sen görürsün", Düzenle / Sil), yazma alanı,
 * projenin sohbetleri ve talimat kartı; ilk iletiyle (ya da açılan proje sohbetinde) yalnızca yazışma ve proje çipi.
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
  const max = useTenantLimits().project_instructions_chars
  const project = useProject(projectId, true)
  const chats = useProjectConversations(projectId, conversationId === null)
  const remove = useDeleteProject()
  const [editing, setEditing] = useState(false)
  const [deleting, setDeleting] = useState(false)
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
              <ProjectChats
                conversations={chats.data}
                loading={chats.isPending}
                error={chats.error}
                onRetry={() => void chats.refetch()}
                onOpen={onOpenConversation}
              />
            ),
            tools: <ProjectChip name={p.name} />,
            onSend: () => setSent(true),
          })}
        </div>
        {!started && <InstructionsCard project={p} max={max} onEdit={() => setEditing(true)} />}
      </div>
      <ProjectFormDialog open={editing} onOpenChange={setEditing} project={p} />
      <ConfirmDialog
        open={deleting}
        onOpenChange={setDeleting}
        title={t("“{{name}}” silinsin mi?", { name: p.name })}
        description={
          n
            ? t("Proje, talimatı ve içindeki {{n}} sohbet kalıcı olarak silinir. Bu işlem geri alınamaz.", {
                n: formatNumber(n),
              })
            : t("Proje ve talimatı kalıcı olarak silinir. İçinde sohbet yok. Bu işlem geri alınamaz.")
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
