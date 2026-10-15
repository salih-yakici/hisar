import { useState } from "react"
import { PlusIcon, ScaleIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { Dialog, DialogContent } from "@/components/ui/dialog"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { errorMessage } from "@/lib/errors"
import { useMcpConnections, useReorderRules, useToolRules } from "../hooks/use-mcp"
import type { ToolRule } from "../types"
import { RuleEditor } from "./tool-rules/rule-editor"
import { RuleRow } from "./tool-rules/rule-row"

/** Kurum kuralları (ADR-049): bağlı sistem araçlarına alan + koşul + sonuç. Sırayla denenir, ilk eşleşen karar verir. */
export function ToolRulesPanel() {
  const rules = useToolRules()
  const connections = useMcpConnections()
  const reorder = useReorderRules()
  const [editing, setEditing] = useState<ToolRule | "new" | null>(null)
  const { t } = useTranslation()
  const approved = (connections.data ?? []).filter((c) => c.status === "approved")

  if (rules.isPending || connections.isPending) return <LoadingSkeleton rows={3} />
  if (rules.isError) return <ErrorState error={rules.error} onRetry={() => rules.refetch()} />
  if (connections.isError) return <ErrorState error={connections.error} onRetry={() => connections.refetch()} />

  const move = (index: number, by: -1 | 1) => {
    const ids = rules.data.map((r) => r.id)
    ;[ids[index], ids[index + by]] = [ids[index + by], ids[index]]
    reorder.mutate(ids, {
      onError: (e) => toast.error(errorMessage(e)),
      onSuccess: (out) => isPendingApproval(out) && toast.info(pendingApprovalMessage()),
    })
  }

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-start justify-between gap-3 rounded-xl border bg-card p-4 text-sm shadow-xs">
        <p className="flex max-w-prose items-start gap-3 text-muted-foreground">
          <ScaleIcon aria-hidden className="mt-0.5 size-4 shrink-0 text-primary" />
          {t(
            "Kurallar bir araç çağrısının girdisine bakar: “gün en çok 5”, “proje SCRUM”. Yukarıdan aşağı denenir, ilk eşleşen karar verir. Kurallar yalnızca daraltır: kapalı bir aracı açmaz, onayı kaldırmaz."
          )}
        </p>
        {approved.length > 0 && (
          <Button size="sm" onClick={() => setEditing("new")}>
            <PlusIcon aria-hidden /> {t("Kural ekle")}
          </Button>
        )}
      </div>

      {rules.data.length === 0 ? (
        <EmptyState
          description={
            approved.length
              ? t(
                  "Henüz kural yok. Örneğin izin talebinde 5 günden uzun izinleri engelleyebilir ya da onaya bağlayabilirsin."
                )
              : t("Kural yazmak için önce onaylı bir bağlantın olmalı.")
          }
          action={approved.length ? <Button onClick={() => setEditing("new")}>{t("İlk kuralı ekle")}</Button> : null}
        />
      ) : (
        <ol className="flex flex-col divide-y rounded-xl border bg-card shadow-xs" aria-label={t("Kurallar")}>
          {rules.data.map((rule, index) => (
            <RuleRow
              key={rule.id}
              rule={rule}
              index={index}
              last={index === rules.data.length - 1}
              busy={reorder.isPending}
              onMove={(by) => move(index, by)}
              onEdit={() => setEditing(rule)}
            />
          ))}
        </ol>
      )}

      <Dialog open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-2xl">
          {editing && (
            <RuleEditor
              key={editing === "new" ? "new" : editing.id}
              rule={editing === "new" ? null : editing}
              connections={approved}
              onDone={() => setEditing(null)}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  )
}
