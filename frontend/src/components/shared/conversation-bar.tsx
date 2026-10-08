import { useState } from "react"
import { HistoryIcon, PlusIcon, Trash2Icon } from "lucide-react"
import { useTranslation } from "react-i18next"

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
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet"
import type { Conversation } from "@/lib/conversations"
import { formatDateTime } from "@/lib/format"

/**
 * Konuşma geçmişi çubuğu (ADR-032): açık konuşmanın başlığı, "Yeni sohbet" ve geçmiş çekmecesi (aç, sil,
 * hepsini sil). Veri çekmez; liste ve işlemler çağırandan. Sohbetler yalnızca sahibine görünür.
 */
export function ConversationBar({
  conversations,
  loading,
  error,
  onRetry,
  activeId,
  onOpen,
  onNew,
  onDelete,
  onDeleteAll,
  note,
}: {
  conversations: Conversation[] | undefined
  loading: boolean
  error: unknown
  onRetry: () => void
  activeId: string | null
  onOpen: (id: string) => void
  onNew: () => void
  onDelete: (id: string) => Promise<unknown>
  onDeleteAll: () => Promise<unknown>
  /** Geçmişe yazılmayan durum (ör. kaydedilmemiş ayarla deneme) */
  note?: string
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const active = conversations?.find((c) => c.id === activeId)
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <p className="min-w-0 truncate text-[13px] text-muted-foreground">
        {note ?? active?.title ?? ""}
      </p>
      <div className="flex shrink-0 gap-2">
        <Button variant="outline" size="sm" onClick={onNew} disabled={activeId === null && !note}>
          <PlusIcon aria-hidden /> {t("Yeni sohbet")}
        </Button>
        <Sheet open={open} onOpenChange={setOpen}>
          <SheetTrigger asChild>
            <Button variant="outline" size="sm">
              <HistoryIcon aria-hidden /> {t("Geçmiş")}
              {conversations && conversations.length > 0 && (
                <span className="text-muted-foreground tabular-nums">{conversations.length}</span>
              )}
            </Button>
          </SheetTrigger>
          <SheetContent className="flex w-full flex-col gap-0 sm:max-w-md">
            <SheetHeader>
              <SheetTitle>{t("Sohbet geçmişi")}</SheetTitle>
              <SheetDescription>
                {t("Sohbetlerini yalnızca sen görürsün; kurum yöneticisi de göremez. Bir süre sonra otomatik silinir.")}
              </SheetDescription>
            </SheetHeader>
            <div className="min-h-0 flex-1 overflow-y-auto px-4">
              {loading ? (
                <LoadingSkeleton rows={4} />
              ) : error ? (
                <ErrorState error={error} onRetry={onRetry} />
              ) : !conversations || conversations.length === 0 ? (
                <p className="py-6 text-sm text-muted-foreground">
                  {t("Henüz kayıtlı sohbet yok. Sorduğun sorular ve cevaplar burada saklanır.")}
                </p>
              ) : (
                <ul className="flex flex-col divide-y">
                  {conversations.map((c) => (
                    <li key={c.id} className="flex items-center gap-2 py-2">
                      <button
                        type="button"
                        onClick={() => {
                          onOpen(c.id)
                          setOpen(false)
                        }}
                        aria-current={c.id === activeId ? "true" : undefined}
                        className="flex min-w-0 flex-1 flex-col items-start rounded-md px-2 py-1.5 text-left outline-none hover:bg-accent focus-visible:ring-3 focus-visible:ring-ring/50 aria-[current]:bg-accent"
                      >
                        <span className="w-full truncate text-sm font-medium">{c.title}</span>
                        <span className="text-xs text-muted-foreground tabular-nums">
                          {formatDateTime(c.updated_at)} · {t("{{count}} ileti", { count: c.message_count })}
                        </span>
                      </button>
                      <Button
                        variant="ghost"
                        size="icon"
                        aria-label={t("{{title}} sohbetini sil", { title: c.title })}
                        onClick={() => void onDelete(c.id)}
                      >
                        <Trash2Icon aria-hidden />
                      </Button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            {conversations && conversations.length > 0 && (
              <SheetFooter>
                <AlertDialog>
                  <AlertDialogTrigger asChild>
                    <Button variant="outline" className="text-destructive">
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
                      <AlertDialogAction onClick={() => void onDeleteAll().then(() => setOpen(false))}>
                        {t("Hepsini sil")}
                      </AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              </SheetFooter>
            )}
          </SheetContent>
        </Sheet>
      </div>
    </div>
  )
}
