/** Kural satırı: özet, aç-kapat, sırala, düzenle, sil. */
import { useState } from "react"
import { ArrowDownIcon, ArrowUpIcon, PencilIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { StatusBadge } from "@/components/shared/status-badge"
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Switch } from "@/components/ui/switch"
import { isPendingApproval, pendingApprovalMessage } from "@/lib/change-request"
import { errorMessage } from "@/lib/errors"
import { useDeleteRule, useUpdateRule } from "../../hooks/use-mcp"
import type { ToolRule, ToolRuleInput } from "../../types"
import { EFFECTS, OPS, NO_VALUE, CHANNELS, ALL, valueText } from "./labels"

export function RuleRow({
  rule,
  index,
  last,
  busy,
  onMove,
  onEdit,
}: {
  rule: ToolRule
  index: number
  last: boolean
  busy: boolean
  onMove: (by: -1 | 1) => void
  onEdit: () => void
}) {
  const { t } = useTranslation()
  const update = useUpdateRule()
  const effect = EFFECTS[rule.effect]
  const conditions = (rule.conditions ?? [])
    .map((c) => [c.field, t(OPS[c.op]), NO_VALUE.includes(c.op) ? "" : valueText(c.value)].filter(Boolean).join(" "))
    .join(t(" ve "))
  const scope = [
    rule.assistants?.length ? rule.assistants.join(", ") : t("Bütün asistanlar"),
    rule.channels?.length ? rule.channels.map((c) => t(CHANNELS[c])).join(", ") : t("bütün kanallar"),
  ].join(" · ")
  const toggle = (enabled: boolean) => {
    const body: ToolRuleInput = {
      name: rule.name,
      connection: rule.connection,
      tool: rule.tool,
      conditions: rule.conditions,
      effect: rule.effect,
      message: rule.message,
      assistants: rule.assistants,
      channels: rule.channels,
      enabled,
    }
    update.mutate(
      { id: rule.id, body },
      {
        onError: (e) => toast.error(errorMessage(e)),
        onSuccess: (out) => isPendingApproval(out) && toast.info(pendingApprovalMessage()),
      }
    )
  }
  return (
    <li className="flex flex-wrap items-center gap-x-4 gap-y-2 p-4">
      <span className="w-6 text-sm text-muted-foreground tabular-nums" aria-hidden>
        {index + 1}.
      </span>
      <div className={`flex min-w-0 flex-1 basis-64 flex-col gap-1 ${rule.enabled ? "" : "opacity-60"}`}>
        <span className="flex flex-wrap items-center gap-2">
          <span className="font-medium break-words">{rule.name}</span>
          <StatusBadge tone={effect.tone}>{t(effect.label)}</StatusBadge>
          {!rule.enabled && <StatusBadge tone="neutral">{t("Kapalı")}</StatusBadge>}
        </span>
        <span className="font-mono text-xs break-all text-muted-foreground" translate="no">
          {rule.connection} / {rule.tool === ALL ? t("bütün araçlar") : rule.tool}
        </span>
        <span className="text-xs break-words text-muted-foreground">
          {conditions ? t("Koşul: {{conditions}}", { conditions }) : t("Koşulsuz")} · {scope}
        </span>
      </div>
      <div className="flex items-center gap-1">
        <Button
          size="icon"
          variant="ghost"
          disabled={index === 0 || busy}
          onClick={() => onMove(-1)}
          aria-label={t("{{name}} kuralını yukarı taşı", { name: rule.name })}
        >
          <ArrowUpIcon aria-hidden />
        </Button>
        <Button
          size="icon"
          variant="ghost"
          disabled={last || busy}
          onClick={() => onMove(1)}
          aria-label={t("{{name}} kuralını aşağı taşı", { name: rule.name })}
        >
          <ArrowDownIcon aria-hidden />
        </Button>
        <Switch
          checked={rule.enabled}
          disabled={update.isPending}
          onCheckedChange={toggle}
          aria-label={t("{{name}} kuralı etkin", { name: rule.name })}
          className="mx-2"
        />
        <Button
          size="sm"
          variant="outline"
          onClick={onEdit}
          aria-label={t("{{name}} kuralını düzenle", { name: rule.name })}
        >
          <PencilIcon aria-hidden /> {t("Düzenle")}
        </Button>
        <DeleteRule rule={rule} />
      </div>
    </li>
  )
}
function DeleteRule({ rule }: { rule: ToolRule }) {
  const [open, setOpen] = useState(false)
  const remove = useDeleteRule()
  const { t } = useTranslation()
  const confirm = async () => {
    let out: unknown
    try {
      out = await remove.mutateAsync(rule.id)
    } catch {
      return
    }
    if (isPendingApproval(out)) toast.info(pendingApprovalMessage())
    else toast.success(t("Kural silindi."))
    setOpen(false)
  }
  return (
    <AlertDialog open={open} onOpenChange={(next) => !remove.isPending && setOpen(next)}>
      <AlertDialogTrigger asChild>
        <Button
          size="sm"
          variant="ghost"
          className="text-destructive hover:text-destructive"
          aria-label={t("{{name}} kuralını sil", { name: rule.name })}
        >
          {t("Sil")}
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle className="break-words">
            {t("“{{name}}” silinsin mi?", { name: rule.name })}
          </AlertDialogTitle>
          <AlertDialogDescription>
            {t("Kural hemen devreden çıkar; çalışan sohbetlerdeki sonraki araç çağrıları buna bakmaz.")}
          </AlertDialogDescription>
        </AlertDialogHeader>
        {remove.isError && (
          <p role="alert" className="text-sm text-destructive">
            {errorMessage(remove.error)}
          </p>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={remove.isPending}>{t("Vazgeç")}</AlertDialogCancel>
          <Button variant="destructive" onClick={() => void confirm()} disabled={remove.isPending}>
            {remove.isPending ? t("Siliniyor…") : t("Kuralı sil")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
