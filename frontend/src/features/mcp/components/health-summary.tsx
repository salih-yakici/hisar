/** Listenin sağlık özeti ve "Şimdi denetle": yalnızca onaylı, kurum hesabıyla çalışan bağlantılar. */
import { useTranslation } from "react-i18next"
import { toast } from "sonner"
import { cn } from "cn"

import { Button } from "@/components/ui/button"
import { type Health, hasSharedHealth, healthCounts } from "@/features/mcp/connection-health"
import { useCheckConnections } from "@/features/mcp/hooks/use-connection-check"
import type { McpConnection } from "@/features/mcp/types"
import { errorMessage } from "@/lib/errors"

export function HealthSummary({ connections }: { connections: McpConnection[] }) {
  const { t } = useTranslation()
  const check = useCheckConnections()
  const checked = connections.filter(hasSharedHealth)
  if (checked.length === 0) return null
  const counts = healthCounts(checked)
  const count = (status: Health["status"]) => counts.get(status) ?? 0
  const parts = [
    { count: count("ok"), text: t("{{count}} çalışıyor", { count: count("ok") }), bad: false },
    { count: count("slow"), text: t("{{count}} yavaş", { count: count("slow") }), bad: false },
    { count: count("unreachable"), text: t("{{count}} ulaşılamıyor", { count: count("unreachable") }), bad: true },
    { count: count("auth_failed"), text: t("{{count}} kimlik hatası", { count: count("auth_failed") }), bad: true },
    { count: count("unknown"), text: t("{{count}} denenmedi", { count: count("unknown") }), bad: false },
  ].filter((p) => p.count > 0)
  const run = () =>
    check.mutate(
      checked.map((c) => c.id),
      {
        onSuccess: (failures) => {
          if (failures.length === 0) toast.success(t("Bağlantılar denetlendi."))
          else
            toast.warning(t("{{count}} bağlantı denetlenemedi", { count: failures.length }), {
              description: errorMessage(failures[0]),
            })
        },
      }
    )
  return (
    <div className="flex flex-1 flex-wrap items-center justify-between gap-x-3 gap-y-1">
      <p role="status" className="flex flex-wrap gap-x-3 text-label text-muted-foreground tabular-nums">
        {parts.map((p) => (
          <span key={p.text} className={cn(p.bad && "font-medium text-destructive")}>
            {p.text}
          </span>
        ))}
      </p>
      <Button size="sm" variant="ghost" className="ml-auto" disabled={check.isPending} onClick={run}>
        {check.isPending ? t("Denetleniyor…") : t("Şimdi denetle")}
      </Button>
    </div>
  )
}
