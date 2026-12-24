/** Sohbette sesli konuşma (SES S6): yazı kutusundaki mikrofon düğmesi ve basınca sohbetin yerine geçen sesli görünüm.
 * `voice` verilmezse ikisi de yok. Dene'de basınca görüşme başlar. Sohbet ekranında (`voice.call`) iki adım: düğme
 * yalnız görünümü açar, saklama notu tam metniyle görünür; mikrofon ve bağlantı "Görüşmeyi başlat"a basınca (GDS Kabul
 * 1b, security şartı). İki yolda da başlangıç tıklamadır: tarayıcı sesi kullanıcı hareketi olmadan çalmaz. */
import { useState } from "react"
import { AudioLinesIcon, MicIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@/components/ui/button"
import type { VoiceRun } from "@/lib/voice-call/state"
import { useVoiceCall } from "./use-voice-call"
import { VoiceStage } from "./voice-stage"

import type { ChatVoice } from "@/components/shared/chat/conversation-types"

const NO_VOICE = () => Promise.reject(new Error("voice_channel_off"))

/** `onRun`: sesli koşunun adımları ve cevabı (Playground çalışma paneli). */
export function useChatVoice(voice: ChatVoice | undefined, disabled: boolean, onRun?: (run: VoiceRun) => void) {
  const { t } = useTranslation()
  const call = useVoiceCall(voice?.start ?? NO_VOICE, onRun)
  const [open, setOpen] = useState(false)

  const stage =
    voice && open ? (
      <VoiceStage
        call={call}
        orb={voice.orb}
        note={voice.note}
        title={voice.title}
        onClose={() => void call.end().then(() => setOpen(false))}
      />
    ) : null

  const button = voice ? (
    <Button
      type="button"
      variant="outline"
      size="icon"
      className="size-11 sm:size-9"
      aria-label={voice.call ? t("Sesli görüşme başlat") : t("Sesli konuş")}
      title={
        voice.call
          ? t("Sesli görüşme başlat: asistanla mikrofondan konuş")
          : t("Sesli konuş: asistanla mikrofondan görüş")
      }
      disabled={disabled}
      onClick={() => {
        setOpen(true)
        // Önceki görüşmenin yazısı ya da hatası kalmaz: her açılış temiz boşta ekranı
        if (voice.call) call.reset()
        else void call.start()
      }}
    >
      {voice.call ? <AudioLinesIcon aria-hidden /> : <MicIcon aria-hidden />}
    </Button>
  ) : null

  return { stage, button }
}
