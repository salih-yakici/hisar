import { useRef } from "react"
import { FileTextIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"
import { useDeleteDocument } from "@/features/collections/hooks/use-collections"
import { ACCEPT_ATTRIBUTE } from "@/features/collections/schemas"
import { errorMessage } from "@/lib/errors"
import type { useSetupDocuments } from "./hooks/use-setup-documents"
import { FileDrop, StepActions, StepHead, type StepProps } from "./setup-parts"

export function StepDocuments({
  onBack,
  onSkip,
  documents: { documents, uploads, busy, collectionName, add },
}: StepProps & { documents: ReturnType<typeof useSetupDocuments> }) {
  const { t } = useTranslation()
  const drop = useRef<HTMLButtonElement>(null)
  const remove = useDeleteDocument()
  return (
    <>
      <StepHead
        step={3}
        title={t("Neyi bilsin?")}
        lead={t(
          "İzin yönetmeliği, sık sorulan sorular gibi herkesin sorduğu belgelerle başla. Bütün çalışanlar bu belgelerden cevap alabilir."
        )}
      />
      <div className="flex flex-col gap-2.5">
        <FileDrop
          ref={drop}
          multiple
          title={t("Belge seç ya da buraya bırak")}
          hint={t("PDF, Word, Excel ve metin. Verin bu veri merkezinden çıkmaz.")}
          accept={ACCEPT_ATTRIBUTE}
          onFiles={add}
        />
        <p className="text-label text-(--text-subtle)">
          {t("“{{name}}” koleksiyonunda durur; sonra Koleksiyonlar'dan yönetirsin.", { name: collectionName })}
        </p>
        {documents.length + uploads.length > 0 && (
          <ul aria-live="polite" aria-busy={busy} className="setup-rows">
            {uploads.map((u) => (
              <li key={u.key}>
                <FileTextIcon aria-hidden className="size-4.5 shrink-0 text-(--text-subtle)" />
                <div className="flex min-w-0 flex-1 flex-col gap-1.5">
                  <span className="truncate">{u.name}</span>
                  {u.state === "error" ? (
                    <span className="text-label text-destructive">{u.message}</span>
                  ) : (
                    <Progress
                      value={Math.round(u.progress * 100)}
                      aria-label={t("{{name}} yükleniyor", { name: u.name })}
                    />
                  )}
                </div>
              </li>
            ))}
            {documents.map((d) => (
              <li key={d.id}>
                <FileTextIcon aria-hidden className="size-4.5 shrink-0 text-(--text-subtle)" />
                <span className="min-w-0 flex-1 truncate">{d.filename}</span>
                <Button
                  type="button"
                  variant="ghost"
                  className="text-(--lp-label)"
                  disabled={remove.isPending}
                  aria-label={t("{{name}} belgesini kaldır", { name: d.filename })}
                  onClick={() =>
                    remove.mutate(d.id, {
                      onSuccess: () => drop.current?.focus(),
                      onError: (error) => toast.error(errorMessage(error)),
                    })
                  }
                >
                  {t("Kaldır")}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <StepActions next={t("Devam")} onBack={onBack} onSkip={onSkip} />
    </>
  )
}
