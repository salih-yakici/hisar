/** Ucu sil: adı o bağlantıda bir daha verilmez, bağlı kurallara ne olduğu bildirilir. */
import { useState } from "react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { Button } from "@/components/ui/button"
import { AffectedAssistants } from "@/features/mcp/components/affected-assistants"
import { isOpenTool } from "@/features/mcp/connection-status"
import { useConnectionImpact, useDeleteOperation } from "@/features/mcp/hooks/use-mcp"
import { RULE_OUTCOMES } from "@/features/mcp/tool-rule-labels"
import type { ApiOperation, ApiOperationRule, McpConnection } from "@/features/mcp/types"

export function DeleteOperation({
  connection,
  operation,
  onDone,
}: {
  connection: McpConnection
  operation: ApiOperation
  onDone: () => void
}) {
  const { t } = useTranslation()
  const remove = useDeleteOperation()
  const [open, setOpen] = useState(false)
  const impact = useConnectionImpact(connection.slug, open && isOpenTool(connection, operation.name))
  const removed = (rules: ApiOperationRule[]) => {
    const names = rules.map((r) => `${r.name} (${t(RULE_OUTCOMES[r.outcome])})`).join(", ")
    toast.success(
      t("Uç silindi."),
      names ? { description: t("Bu uca bağlı kurallar: {{rules}}", { rules: names }) } : undefined
    )
    onDone()
  }
  return (
    <ConfirmDialog
      open={open}
      onOpenChange={setOpen}
      title={t("Bu uç silinsin mi?")}
      description={t(
        "{{name}} kalıcı olarak silinir; asistanlar artık kullanamaz. Aynı ad bu bağlantıda yeniden verilmez.",
        { name: operation.name }
      )}
      confirmLabel={t("Ucu sil")}
      pendingLabel={t("Siliniyor…")}
      mutation={remove}
      onConfirm={(close) =>
        remove.mutate(
          { id: connection.id, name: operation.name },
          {
            onSuccess: ({ rules }) => {
              close()
              removed(rules)
            },
          }
        )
      }
      trigger={
        <Button type="button" variant="ghost" className="mr-auto text-destructive hover:text-destructive">
          {t("Ucu sil")}
        </Button>
      }
    >
      <AffectedAssistants query={impact} />
    </ConfirmDialog>
  )
}
