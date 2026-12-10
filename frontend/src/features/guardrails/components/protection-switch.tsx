/** Koruma › Taban: kurum anahtarı "Korumayı tamamen kapat" (KYR, ADR-104 Ek 6 madde 5b). Yalnızca
 * `platform.guardrails.floor` (kurum sahibi) görür; kapatmak onay ister, açmak istemez. Kapatma ve açma denetim kaydına
 * yazılır (sunucu). */
import { useId, useState } from "react"
import { useTranslation } from "react-i18next"

import { ConfirmDialog } from "@/components/shared/confirm-dialog"
import { InlineError } from "@/components/shared/inline-error"
import { Switch } from "@/components/ui/switch"
import { useSetProtection } from "../hooks/use-guard"

export function ProtectionSwitch({ off }: { off: boolean }) {
  const { t } = useTranslation()
  const id = useId()
  const set = useSetProtection()
  const [confirming, setConfirming] = useState(false)
  return (
    <div className="flex flex-col gap-1.5 rounded-lg border bg-card p-4">
      <div className="flex items-start justify-between gap-4">
        <label htmlFor={id} className="flex min-w-0 flex-col gap-0.5">
          <span className="text-sm font-medium">{t("Korumayı tamamen kapat")}</span>
          <span className="max-w-prose text-xs text-muted-foreground">
            {t(
              "Kapalıyken taban kuralları, kişisel veri maskeleme, kelime ve kalıp kuralları ve içerik denetimi dahil hiçbir koruma çalışmaz. Bütün asistanlar ve API çağrıları denetimsiz geçer. Kapatma ve açma denetim kaydına yazılır."
            )}
          </span>
        </label>
        <Switch
          id={id}
          checked={off}
          disabled={set.isPending}
          onCheckedChange={(next) => (next ? setConfirming(true) : set.mutate(false))}
        />
      </div>
      {!confirming && <InlineError error={set.error} />}
      <ConfirmDialog
        open={confirming}
        onOpenChange={setConfirming}
        title={t("Koruma tamamen kapatılsın mı?")}
        description={t(
          "Kurumundaki bütün model çağrıları korumasız geçer. Bunu yalnızca sorun giderme gibi geçici durumlarda yap."
        )}
        confirmLabel={t("Korumayı kapat")}
        pendingLabel={t("Kapatılıyor…")}
        mutation={set}
        onConfirm={(close) => set.mutate(true, { onSuccess: close })}
      />
    </div>
  )
}
