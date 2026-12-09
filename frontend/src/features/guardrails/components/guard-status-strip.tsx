/** Koruma sayfasının üstündeki uyarı şeridi (K3): durum ucu servis ya da koruma modeli sağlıksız diyorsa. */
import { GuardHealthStrip } from "@/components/shared/guard-health-strip"
import { useGuardStatus } from "../hooks/use-guard"

export function GuardStatusStrip() {
  const status = useGuardStatus()
  if (!status.data) return null
  const s = status.data.service
  return (
    <GuardHealthStrip
      reachable={s.reachable}
      judgeHealthy={s.judge_healthy}
      judgeSelected={s.judge_model !== null}
      errorAt={s.judge_error_at}
    />
  )
}
