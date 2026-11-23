/** "Üretime al" penceresi (ADR-047): test sürümü ve kurumun kuralları. */
import { ArrowUpRightIcon } from "lucide-react"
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
} from "@/components/ui/dialog"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { errorMessage } from "@/lib/errors"
import { DependencySection } from "../dependency-issues"
import { usePromoteAssistant, usePromoteCheck, useVersion } from "../../hooks/use-assistants"
import { diffDefinitions } from "../../lifecycle"
import type { Assistant } from "../../types"
import { DiffView } from "./diff-view"
import { PublishChecks } from "./publish-dialog"

/** Test sürümünü üretime al (ADR-047): yeni sürüm açılmaz; kurumun kuralları test sürümüyle denetlenir. */
export function PromoteDialog({
  assistant,
  open,
  onOpenChange,
}: {
  assistant: Assistant
  open: boolean
  onOpenChange: (open: boolean) => void
}) {
  const { t } = useTranslation()
  const promote = usePromoteAssistant()
  const check = usePromoteCheck(assistant.id, open)
  const production = useVersion(assistant.id, open ? (assistant.published_version ?? null) : null)
  const tested = useVersion(assistant.id, open ? (assistant.test_version ?? null) : null)

  async function onPromote() {
    try {
      const saved = await promote.mutateAsync({ id: assistant.id })
      if (isPendingApproval(saved)) {
        toast.info(pendingApprovalMessage())
        onOpenChange(false)
        return
      }
      toast.success(
        t("“{{name}}” v{{version}} üretimde; Sohbet, API ve gömülü pencere artık bu sürümü kullanır.", {
          name: saved.name,
          version: saved.published_version,
        })
      )
      onOpenChange(false)
    } catch {
      void check.refetch()
    }
  }

  const diff = production.data && tested.data && diffDefinitions(production.data, tested.data)
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (promote.isPending) return
        onOpenChange(next)
        if (!next) promote.reset()
      }}
    >
      <DialogContent className="max-h-(--dialog-max-height) overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{t("v{{version}} üretime al", { version: assistant.test_version })}</DialogTitle>
          <DialogDescription>
            {assistant.published_version != null
              ? t("Testteki v{{test}} üretime geçer; v{{current}} geçmişte kalır, istediğin an ona dönebilirsin.", {
                  test: assistant.test_version,
                  current: assistant.published_version,
                })
              : t("Testteki sürüm Sohbet'te, API'de ve gömülü pencerede kullanılabilir olur.")}
          </DialogDescription>
        </DialogHeader>
        {check.isPending ? (
          <LoadingSkeleton rows={3} />
        ) : check.isError ? (
          <ErrorState error={check.error} onRetry={() => void check.refetch()} />
        ) : (
          <PublishChecks check={check.data} />
        )}
        <DependencySection assistantId={assistant.id} open={open} target="test" />
        {diff && (
          <section className="flex flex-col gap-2">
            <h3 className="text-sm font-medium">{t("Üretimdeki sürüme göre değişenler")}</h3>
            <DiffView diff={diff} />
          </section>
        )}
        {promote.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(promote.error)}
          </p>
        )}
        <DialogFooter>
          <Button type="button" variant="ghost" disabled={promote.isPending} onClick={() => onOpenChange(false)}>
            {t("Vazgeç")}
          </Button>
          <Button
            type="button"
            disabled={promote.isPending || !check.data?.can_publish}
            onClick={() => void onPromote()}
          >
            <ArrowUpRightIcon aria-hidden />{" "}
            {promote.isPending ? t("Alınıyor…") : check.data?.needs_approval ? t("Onaya gönder") : t("Üretime al")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
