/** Şablon güncellemesi (SK, ADR-080): asistanın şablonunun yeni sürümü — şerit, fark ve "Taslağa uygula". Uygulama
 * yalnızca şablondan gelen alanları değiştirir; yayın kurumun kuralıyla ayrı (yayın penceresi). */
import { useState } from "react"
import { SparklesIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import {
  useApplyTemplateUpdate,
  useDismissTemplateUpdate,
  useTemplateUpdate,
} from "@/features/assistants/hooks/use-assistants"
import { diffDefinitions } from "@/features/assistants/lifecycle"
import type { Assistant } from "@/features/assistants/types"
import { DiffView } from "@/features/assistants/components/lifecycle/diff-view"
import { InlineError } from "@/components/shared/inline-error"

/** `onApplied`: sihirbaz formu yeni taslakla yeniden kurulur (form değerleri yalnızca ilk açılışta okunur). */
export function TemplateUpdate({
  assistant,
  formDirty,
  onApplied,
}: {
  assistant: Assistant
  formDirty: boolean
  onApplied: (updated: Assistant) => void
}) {
  const { t } = useTranslation()
  const [open, setOpen] = useState(false)
  const version = assistant.template_update
  if (version == null) return null
  return (
    <div
      role="status"
      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-primary/30 bg-primary/5 px-3 py-2 text-sm"
    >
      <span className="flex items-center gap-2">
        <SparklesIcon aria-hidden className="size-4 shrink-0 text-primary" />
        {assistant.template_name
          ? t("{{name}} şablonunun yeni sürümü var (v{{to}}).", { name: assistant.template_name, to: version })
          : t("Şablonun yeni sürümü var (v{{to}}).", { to: version })}
      </span>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogTrigger asChild>
          <Button size="sm" variant="outline">
            {t("Farkı gör")}
          </Button>
        </DialogTrigger>
        <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto sm:max-w-2xl">
          {open && (
            <TemplateUpdateDiff
              assistant={assistant}
              formDirty={formDirty}
              onClose={() => setOpen(false)}
              onApplied={onApplied}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}

function TemplateUpdateDiff({
  assistant,
  formDirty,
  onClose,
  onApplied,
}: {
  assistant: Assistant
  formDirty: boolean
  onClose: () => void
  onApplied: (updated: Assistant) => void
}) {
  const { t } = useTranslation()
  const update = useTemplateUpdate(assistant.id, true)
  const apply = useApplyTemplateUpdate()
  const dismiss = useDismissTemplateUpdate()
  const pending = apply.isPending || dismiss.isPending
  const error = apply.error ?? dismiss.error
  if (update.isPending)
    return (
      <>
        <DialogHeader>
          <DialogTitle>{t("Şablonun yeni sürümü")}</DialogTitle>
          <DialogDescription>{t("Fark hazırlanıyor…")}</DialogDescription>
        </DialogHeader>
        <LoadingSkeleton rows={3} />
      </>
    )
  if (update.isError)
    return (
      <>
        <DialogHeader>
          <DialogTitle>{t("Şablonun yeni sürümü")}</DialogTitle>
          <DialogDescription>{t("Fark yüklenemedi.")}</DialogDescription>
        </DialogHeader>
        <ErrorState error={update.error} onRetry={() => void update.refetch()} />
      </>
    )
  const u = update.data
  const ids = assistant.collection_ids
  const diff = diffDefinitions(
    { definition: u.current, collection_ids: ids },
    { definition: u.proposed, collection_ids: ids }
  )
  return (
    <>
      <DialogHeader>
        <DialogTitle>
          {u.from_version
            ? t("{{name}}: v{{from}} → v{{to}}", { name: u.template_name, from: u.from_version, to: u.to_version })
            : t("{{name}}: v{{to}}", { name: u.template_name, to: u.to_version })}
        </DialogTitle>
        <DialogDescription>
          {t(
            "Taslağa uygularsan yalnızca şablondan gelen alanlar değişir. Bağlantılar, alt asistanlar, kurumun skill'leri, koleksiyonlar ve erişim grupları korunur. Yayımlamak için kurumun yayın kuralı geçerli."
          )}
        </DialogDescription>
      </DialogHeader>
      <DiffView diff={diff} />
      {formDirty && (
        <p className="text-sm text-warning">
          {t("Kaydedilmemiş değişikliğin var. Önce kaydet ya da vazgeç, sonra uygula.")}
        </p>
      )}
      {error != null && <InlineError error={error} />}
      <DialogFooter>
        <Button
          variant="outline"
          disabled={pending}
          onClick={
            () =>
              void dismiss
                .mutateAsync({ id: assistant.id, version: u.to_version })
                .then(() => {
                  toast.success(t("Bu sürüm için bildirim kapandı. Daha yeni sürümde yeniden görünür."))
                  onClose()
                })
                .catch(() => {}) // hata iletisi pencerede (dismiss.error)
          }
        >
          {t("Şimdilik değil")}
        </Button>
        <Button
          disabled={pending || formDirty}
          onClick={
            () =>
              // mutateAsync: uygulayınca şerit kalkar (bileşen söner), mutate'in çağrı başına geri çağrısı çalışmaz
              void apply
                .mutateAsync({ id: assistant.id, version: u.to_version })
                .then((updated) => {
                  onApplied(updated)
                  toast.success(t("Şablonun yeni sürümü taslağa uygulandı. Deneyip yayımla."))
                  onClose()
                })
                .catch(() => {}) // hata iletisi pencerede (apply.error)
          }
        >
          {apply.isPending ? t("Uygulanıyor…") : t("Taslağa uygula")}
        </Button>
      </DialogFooter>
    </>
  )
}
