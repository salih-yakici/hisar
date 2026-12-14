/** Koruma sayfasının üstündeki "koruma kapalı" şeridi (KYR): kurum anahtarı kapalıyken herkese; "Korumayı aç" yalnızca
 * `platform.guardrails.floor` iznine (açmak onay istemez). */
import { ShieldOffIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { InlineError } from "@/components/shared/inline-error"
import { Button } from "@/components/ui/button"
import { useSetProtection } from "../hooks/use-guard"

export function ProtectionStrip({ canEdit }: { canEdit: boolean }) {
  const { t } = useTranslation()
  const set = useSetProtection()
  return (
    <div className="flex flex-col gap-2">
      <InlineError
        as="div"
        className="flex flex-wrap items-center gap-3 rounded-lg border border-destructive/30 bg-destructive/5 p-4"
      >
        <ShieldOffIcon aria-hidden className="size-4 shrink-0" />
        <span className="min-w-0 flex-1 basis-56 font-medium">
          {t("Koruma kurum genelinde kapalı. Hiçbir kural uygulanmıyor.")}
        </span>
        {canEdit && (
          <Button size="sm" variant="outline" disabled={set.isPending} onClick={() => set.mutate(false)}>
            {t("Korumayı aç")}
          </Button>
        )}
      </InlineError>
      <InlineError error={set.error} />
    </div>
  )
}
