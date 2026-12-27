/** Ayrıntı panelinde sağlık: son görülen durum, nedeni ve "Şimdi denetle". */
import { useTranslation } from "react-i18next"

import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import { reasonText } from "@/features/mcp/connection-health"
import { type ConnectionCheck, useCheckConnection } from "@/features/mcp/hooks/use-connection-check"
import type { McpConnection } from "@/features/mcp/types"
import { ConnectionState } from "./connection-state"

export function HealthCheck({ connection }: { connection: McpConnection }) {
  const { t } = useTranslation()
  const check = useCheckConnection()
  const reason = connection.identity_mode === "user" ? null : reasonText(connection.health?.reason)
  return (
    <section aria-label={t("Durum")} className="flex flex-col gap-2 rounded-xl border p-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <ConnectionState connection={connection} />
        <Button size="sm" variant="outline" disabled={check.isPending} onClick={() => check.mutate(connection.id)}>
          {check.isPending ? t("Denetleniyor…") : t("Şimdi denetle")}
        </Button>
      </div>
      {reason && <p className="text-label break-words">{reason}</p>}
      {check.isError && <InlineError error={check.error} />}
      <div role="status" className="text-label text-muted-foreground empty:hidden">
        {check.data && <CheckResult result={check.data} connection={connection} />}
      </div>
    </section>
  )
}

/** Son denetimin söylemedikleri: ölçülemedi, yetişmeyen ve denenmeyen uçlar; kişisel hesapta sonucun kendisi. */
function CheckResult({ result, connection }: { result: ConnectionCheck; connection: McpConnection }) {
  const { t } = useTranslation()
  if (!result.measured) return <p>{t("Şu an sonuç alınamadı; son bilinen durum gösteriliyor.")}</p>
  const personal = connection.identity_mode === "user"
  const lines = [
    personal && result.connection.health?.status === "ok" && t("Kendi hesabınla denendi: çalışıyor."),
    personal && result.connection.health?.status === "slow" && t("Kendi hesabınla denendi: yavaş."),
    personal && result.connection.health?.status === "unreachable" && t("Kendi hesabınla denendi: ulaşılamıyor."),
    result.unfinished > 0 &&
      t("{{count}} uç süreye yetişmedi; biraz sonra yeniden denetle.", { count: result.unfinished }),
  ].filter((x): x is string => !!x)
  if (lines.length === 0 && result.skipped.length === 0) return <p>{t("Denetlendi.")}</p>
  return (
    <ul className="flex flex-col gap-1">
      {lines.map((line) => (
        <li key={line}>{line}</li>
      ))}
      {result.skipped.map((s) => (
        <li key={s.name} className="break-words">
          <span className="font-mono text-xs" translate="no">
            {s.name}
          </span>
          {": "}
          {reasonText(s.reason) ?? t("Denetlenmedi.")}
        </li>
      ))}
    </ul>
  )
}
