import { AudioLinesIcon, MicIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { EmptyState } from "@/components/shared/empty-state"
import { ErrorState } from "@/components/shared/error-state"
import { LoadingSkeleton } from "@/components/shared/loading-skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { useVoices } from "../hooks/use-voice"
import { useVoiceAvailability } from "@/lib/speech/hooks"
import { SttPanel } from "./stt-panel"
import { TtsPanel } from "./tts-panel"

/** Ses Stüdyosu (SES S2): seslendirme ve yazıya dökme denemesi; ses vurgusu magenta (DNA › Ses vurgusu). */
export function VoiceStudio() {
  const { t } = useTranslation()
  const availability = useVoiceAvailability()
  const voices = useVoices(!!availability.data?.tts)

  if (availability.isPending || (availability.data?.tts && voices.isPending)) return <LoadingSkeleton rows={6} />
  if (availability.isError) return <ErrorState error={availability.error} onRetry={() => void availability.refetch()} />
  if (voices.isError) return <ErrorState error={voices.error} onRetry={() => void voices.refetch()} />
  const { stt, tts } = availability.data
  if (!stt && !tts)
    return (
      <EmptyState
        art="ses-studyosu"
        description={t(
          "Ses modelleri bu kurulumda açık değil. Operatör konuşmadan yazıya ve yazıdan sese modellerini açınca stüdyo burada çalışır."
        )}
      />
    )

  return (
    <Tabs defaultValue={tts ? "tts" : "stt"} className="flex flex-col gap-5">
      <TabsList>
        <TabsTrigger value="tts" disabled={!tts}>
          <AudioLinesIcon aria-hidden />
          {t("Yazıdan sese")}
        </TabsTrigger>
        <TabsTrigger value="stt" disabled={!stt}>
          <MicIcon aria-hidden />
          {t("Sesten yazıya")}
        </TabsTrigger>
      </TabsList>
      <div className="rounded-xl border border-t-4 border-t-voice bg-card p-5 sm:p-6">
        <TabsContent value="tts">{tts && <TtsPanel voices={voices.data ?? []} />}</TabsContent>
        <TabsContent value="stt">{stt && <SttPanel />}</TabsContent>
      </div>
    </Tabs>
  )
}
