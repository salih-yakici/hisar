import { useState } from "react"
import { CheckIcon, CopyIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"

/** "Kopyalandı" geri bildiriminin süresi. */
const COPIED_MS = 2_000

/** Panoya kopyala; sonuç ekran okuyucuya bildirilir (aria-live). */
export function CopyButton({ value, label }: { value: string; label?: string }) {
  const { t } = useTranslation()
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle")
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value)
      setState("copied")
    } catch {
      setState("failed")
    }
    window.setTimeout(() => setState("idle"), COPIED_MS)
  }
  return (
    <Button type="button" variant="outline" size="sm" onClick={copy}>
      {state === "copied" ? <CheckIcon aria-hidden /> : <CopyIcon aria-hidden />}
      <span aria-live="polite">
        {state === "copied" ? t("Kopyalandı") : state === "failed" ? t("Kopyalanamadı") : (label ?? t("Kopyala"))}
      </span>
    </Button>
  )
}
