/** Koruma sayfasının üstündeki uyarı şeritleri: kurum anahtarı kapalıysa "koruma kapalı" (KYR), durum ucu servis ya
 * da koruma modeli sağlıksız diyorsa sağlık şeridi (K3). */
import { GuardHealthStrip } from "@/components/shared/guard-health-strip"
import { useGuardStatus } from "../hooks/use-guard"
import { ProtectionStrip } from "./protection-strip"

export function GuardStatusStrip({ canEdit }: { canEdit: boolean }) {
  const status = useGuardStatus()
  if (!status.data) return null
  const s = status.data.service
  return (
    <>
      {status.data.protection_off && <ProtectionStrip canEdit={canEdit} />}
      <GuardHealthStrip
        reachable={s.reachable}
        judgeHealthy={s.judge_healthy}
        judgeSelected={s.judge_model !== null}
        errorAt={s.judge_error_at}
      />
    </>
  )
}
