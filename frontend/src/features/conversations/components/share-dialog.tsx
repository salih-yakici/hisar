import { useRef, useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { InlineError } from "@/components/shared/inline-error"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { useFocusReturn } from "@/hooks/use-focus-return"
import { ApiError } from "@/lib/api-error"
import { errorMessage } from "@/lib/errors"
import type { Project, ProjectShares } from "../api"
import { useEditConflict } from "../hooks/use-edit-conflict"
import { useLoadShares, useProjectShares, useSaveShares } from "../hooks/use-project-shares"
import { added, draftOf, has, isDirty, rebaseShares, removedFrom, sharesBody, type ShareDraft } from "../share-draft"
import { ConflictNote } from "./conflict-note"
import { OrgSwitch, ShareList } from "./share-list-parts"
import { ShareRemovalDialog } from "./share-removal-dialog"
import { ShareSearch } from "./share-search"

/** Dolu arama alanında Esc aramayı temizler, pencereyi kapatmaz */
const clearsSearch = (target: EventTarget | null) =>
  target instanceof HTMLInputElement && target.getAttribute("role") === "combobox" && target.value !== ""

/** Paylaş penceresi (PPY maketi; yalnızca sahip): kişi ve departman araması, yetki, tüm kurum. Değişiklikler taslakta,
 * Kaydet'le birlikte gider; erişim kaldırılıyorsa önce onay istenir. */
export function ShareDialog({
  project,
  canShareOrg,
  open,
  onOpenChange,
}: {
  project: Project
  /** `conversations.projects.share_org` izni (rotadan); yaptırım sunucuda */
  canShareOrg: boolean
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { t } = useTranslation()
  const focus = useFocusReturn()
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        className="flex max-h-[calc(100dvh-2rem)] flex-col sm:max-w-xl"
        {...focus}
        onEscapeKeyDown={(e) => clearsSearch(e.target) && e.preventDefault()}
      >
        <DialogHeader>
          <DialogTitle className="pr-8 leading-snug break-words">
            {t("“{{name}}” projesini paylaş", { name: project.name })}
          </DialogTitle>
          <DialogDescription>
            {t(
              "Eklediklerin projenin adını, talimatını ve hazır prompt'larını görür. Sohbetler paylaşılmaz; herkes yalnızca kendi sohbetini görür."
            )}
          </DialogDescription>
        </DialogHeader>
        <SharePanel project={project} canShareOrg={canShareOrg} onClose={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  )
}

function SharePanel({
  project,
  canShareOrg,
  onClose,
}: {
  project: Project
  canShareOrg: boolean
  onClose: () => void
}) {
  const { data, error, isPending, refetch } = useProjectShares(project.id)
  if (isPending) return <LoadingSkeleton rows={3} />
  if (!data) {
    const off = error instanceof ApiError && error.code === "project_sharing_disabled"
    return <ErrorState error={error} onRetry={off ? undefined : () => void refetch()} />
  }
  return <ShareEditor project={project} shares={data} canShareOrg={canShareOrg} onClose={onClose} />
}

/** 422 ayrıntısı: `shares` too_many ya da kurumda bulunamayan satırlar (`users.<sıra>`, `groups.<sıra>`) */
function readRejection(error: unknown, draft: ShareDraft) {
  if (!(error instanceof ApiError) || error.code !== "validation_error") return null
  if (error.details.some((d) => d.field === "shares" && d.issue === "too_many")) return { tooMany: true, missing: [] }
  const names = new Map<string, string>([
    ...draft.users.map((u, i) => [`users.${i}`, u.email] as const),
    ...draft.groups.map((g, i) => [`groups.${i}`, g.path] as const),
  ])
  const missing = error.details.flatMap((d) => (d.issue === "not_found" ? (names.get(d.field) ?? []) : []))
  return missing.length ? { tooMany: false, missing } : null
}

function ShareEditor({
  project,
  shares,
  canShareOrg,
  onClose,
}: {
  project: Project
  shares: ProjectShares
  canShareOrg: boolean
  onClose: () => void
}) {
  const { t } = useTranslation()
  const save = useSaveShares(project.id)
  const [draft, setDraft] = useState(() => draftOf(shares))
  const [failure, setFailure] = useState<string | null>(null)
  const [confirming, setConfirming] = useState(false)
  const search = useRef<HTMLInputElement>(null)
  const { base, conflict, resolve, toggle } = useEditConflict({
    row: shares,
    load: useLoadShares(project.id),
    toDraft: draftOf,
    merge: rebaseShares,
    onDraft: setDraft,
  })
  const dirty = isDirty(base, draft)
  const removed = removedFrom(base, draft)
  const edit = (next: ShareDraft) => {
    setDraft(next)
    setFailure(null)
  }

  const fail = (error: unknown) => {
    const rejection = readRejection(error, draft)
    setFailure(
      !rejection
        ? errorMessage(error)
        : rejection.tooMany
          ? t(
              "Bu proje daha fazla kişi ya da departmanla paylaşılamıyor. Yer açmak için birini listeden çıkar; sınırı kurum yöneticin belirler."
            )
          : t("Kurumda bulunamadı: {{names}}. Listeden çıkarıp yeniden kaydet.", {
              names: rejection.missing.join(", "),
            })
    )
  }
  const submit = () => {
    setFailure(null)
    save.mutate(sharesBody(draft, base.version), {
      onSuccess: () => {
        toast.success(t("Paylaşım kaydedildi."))
        onClose()
      },
      onError: (error) => void resolve(error, draft).then((handled) => (handled ? undefined : fail(error)), fail),
    })
  }
  const asks = removed.org || removed.users.length + removed.groups.length > 0

  return (
    <>
      <div className="-mx-4 flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto px-4 pb-1">
        <ShareSearch inputRef={search} isListed={(s) => has(draft, s)} onAdd={(s) => edit(added(draft, s))} />
        <OrgSwitch
          checked={draft.everyone}
          disabled={!canShareOrg && !draft.everyone && !base.everyone}
          onChange={(everyone) => edit({ ...draft, everyone })}
        />
        <ShareList owner={project.owner_email ?? t("Sen")} draft={draft} base={base} onChange={edit} />
        <p className="text-xs text-muted-foreground">
          {t(
            "Görüntüleyebilir: projeyi görür, kendi sohbetini açar. Düzenleyebilir: ayrıca adı, talimatı ve prompt'ları değiştirir. Paylaşımı ve silmeyi yalnızca sen yaparsın."
          )}
        </p>
      </div>
      {conflict && <ConflictNote latest={conflict.latest} nothingLeft={!dirty} onToggle={() => toggle(draft)} />}
      <InlineError>{failure}</InlineError>
      <DialogFooter>
        <Button variant="outline" onClick={onClose}>
          {t("Vazgeç")}
        </Button>
        <Button disabled={!dirty || save.isPending} onClick={() => (asks ? setConfirming(true) : submit())}>
          {save.isPending ? t("Kaydediliyor…") : t("Kaydet")}
        </Button>
      </DialogFooter>
      <ShareRemovalDialog removed={removed} open={confirming} onOpenChange={setConfirming} onConfirm={submit} />
    </>
  )
}
