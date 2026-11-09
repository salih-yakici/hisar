import { HistoryIcon } from "lucide-react"
import { useId, useState } from "react"
import { useTranslation } from "react-i18next"

import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Button } from "@/components/ui/button"
import { useVoiceUsage } from "../hooks/use-library"
import { SynthesisList } from "./synthesis-list"

/** Kurum sesinin kullanım geçmişi (S4b; yönetici): açılınca son 50 seslendirme. */
export function VoiceUsage({ voiceId }: { voiceId: string }) {
  const { t } = useTranslation()
  const id = useId()
  const [open, setOpen] = useState(false)
  const usage = useVoiceUsage(voiceId, open)
  return (
    <div className="flex flex-col gap-2">
      <Button
        size="sm"
        variant="ghost"
        className="self-start"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((v) => !v)}
      >
        <HistoryIcon aria-hidden />
        {open ? t("Kullanım geçmişini gizle") : t("Kullanım geçmişi")}
      </Button>
      {open && (
        <div id={id}>
          {usage.isPending && <LoadingSkeleton rows={2} />}
          {usage.isError && <ErrorState error={usage.error} onRetry={() => void usage.refetch()} />}
          {usage.data &&
            (usage.data.length === 0 ? (
              <p className="text-sm text-muted-foreground">{t("Bu ses henüz seslendirmede kullanılmadı.")}</p>
            ) : (
              <SynthesisList items={usage.data} showVoice={false} />
            ))}
        </div>
      )}
    </div>
  )
}
