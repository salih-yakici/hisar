import { Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { cn } from "cn"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import type { Conversation } from "@/lib/chat/api"
import { GROUP_LABELS, groupByDay } from "../grouping"

/**
 * Sohbet geçmişi (ADR-037): kişinin bütün konuşmaları, güne göre gruplu, hedef adıyla. Veri çekmez; liste ve
 * işlemler çağırandan. Sohbetler yalnızca sahibine görünür (ADR-032).
 */
export function ConversationList({
  conversations,
  loading,
  error,
  onRetry,
  activeId,
  onOpen,
  onDelete,
  onDeleteAll,
  now,
}: {
  conversations: Conversation[] | undefined
  loading: boolean
  error: unknown
  onRetry: () => void
  activeId: string | null
  onOpen: (conversation: Conversation) => void
  onDelete: (id: string) => Promise<unknown>
  onDeleteAll: () => Promise<unknown>
  /** Gruplama için "şimdi" (test) */
  now?: Date
}) {
  const { t } = useTranslation()
  if (loading) return <LoadingSkeleton rows={4} />
  if (error) return <ErrorState error={error} onRetry={onRetry} />
  if (!conversations || conversations.length === 0) {
    return (
      <p className="px-2 py-4 text-[13px] text-muted-foreground">
        {t("Henüz sohbetin yok. Sorduğun sorular ve cevaplar burada saklanır; yalnızca sen görürsün.")}
      </p>
    )
  }
  return (
    <div className="flex min-h-0 flex-col gap-3">
      <nav aria-label={t("Sohbet geçmişi")} className="flex min-h-0 flex-col gap-3 overflow-y-auto">
        {groupByDay(conversations, now).map((group) => (
          <section key={group.key} className="flex flex-col gap-1">
            <h3 className="px-2 text-xs font-medium text-muted-foreground">{t(GROUP_LABELS[group.key])}</h3>
            <ul className="flex flex-col">
              {group.items.map((c) => (
                <li key={c.id} className="group/item flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => onOpen(c)}
                    aria-current={c.id === activeId ? "true" : undefined}
                    className="flex min-w-0 flex-1 flex-col items-start rounded-md px-2 py-1.5 text-left outline-none hover:bg-accent focus-visible:ring-3 focus-visible:ring-ring/50 aria-[current]:bg-accent"
                  >
                    <span className="w-full truncate text-[13px]">{c.title}</span>
                    {c.target_name && <span className="sr-only">, </span>}
                    {c.target_name && (
                      <span className="w-full truncate text-xs text-muted-foreground">{c.target_name}</span>
                    )}
                  </button>
                  <Button
                    variant="ghost"
                    size="icon"
                    // Silme ikonu satıra gelince, odakta ve açık sohbette; dokunmatikte hep görünür
                    className={cn(
                      "size-8 shrink-0 text-muted-foreground opacity-0 group-hover/item:opacity-100 focus-visible:opacity-100 [@media(hover:none)]:opacity-100",
                      c.id === activeId && "opacity-100"
                    )}
                    aria-label={t("{{title}} sohbetini sil", { title: c.title })}
                    onClick={() => void onDelete(c.id)}
                  >
                    <Trash2Icon aria-hidden />
                  </Button>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </nav>
      <AlertDialog>
        <AlertDialogTrigger asChild>
          <Button variant="ghost" size="sm" className="self-start text-muted-foreground">
            {t("Tüm sohbet geçmişimi sil")}
          </Button>
        </AlertDialogTrigger>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("Tüm sohbet geçmişin silinsin mi?")}</AlertDialogTitle>
            <AlertDialogDescription>
              {t("Bütün asistan ve koleksiyon sohbetlerin kalıcı olarak silinir. Geri alınamaz.")}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{t("Vazgeç")}</AlertDialogCancel>
            <AlertDialogAction onClick={() => void onDeleteAll()}>{t("Hepsini sil")}</AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}
