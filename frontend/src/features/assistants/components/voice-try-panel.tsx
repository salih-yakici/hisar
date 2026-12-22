/** Sesli dene (SES S6, ADR-089): asistanla mikrofondan konuşma — canlı yazı, tur başına STT / LLM / TTS ms, araya
 * girme. Yayındaki sürüm ve ses kanalı ayarları geçerli; görüşme metni saklanmaz. */
import { MicIcon, PhoneOffIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@/components/ui/button"
import { useVoiceCall } from "@/components/shared/voice-call/use-voice-call"
import { VoiceCallView } from "@/components/shared/voice-call/voice-call-view"
import { useVoiceSession } from "../hooks/use-assistants"
import type { Assistant } from "../types"

export function VoiceTryPanel({ assistant }: { assistant: Assistant }) {
  const { t } = useTranslation()
  const session = useVoiceSession()
  const call = useVoiceCall(() => session.mutateAsync({ assistantId: assistant.id }))
  const { phase, start, end } = call
  const published = assistant.published_version != null

  return (
    <div className="flex flex-col gap-4 rounded-lg border p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-1">
          <h3 className="text-sm font-medium">{t("Sesli dene")}</h3>
          <p className="text-label break-words text-muted-foreground">
            {published
              ? t(
                  "Mikrofonla yayındaki sürümle konuş. Ses kanalı ayarları (ses, karşılama, sessizlikte kapanma) geçerli. Görüşmenin yazısı denetim için saklanır (Analitik › Sesli görüşmeler); ses saklanmaz."
                )
              : t("Sesli denemek için önce asistanı yayınla; görüşme yayındaki sürümle yapılır.")}
          </p>
        </div>
        {phase === "live" ? (
          <Button variant="outline" onClick={end}>
            <PhoneOffIcon aria-hidden /> {t("Görüşmeyi bitir")}
          </Button>
        ) : (
          <Button onClick={start} disabled={!published || phase === "connecting"}>
            <MicIcon aria-hidden /> {phase === "ended" ? t("Yeniden başlat") : t("Görüşmeyi başlat")}
          </Button>
        )}
      </div>

      <VoiceCallView call={call} showMetrics orb={<MicIcon aria-hidden className="size-8" />} />
    </div>
  )
}
