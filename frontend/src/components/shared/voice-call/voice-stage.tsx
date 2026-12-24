/** Sohbetin sesli görünümü (Playground, Sohbet): ortada küre (asistanın avatarıyla), durum, canlı yazı; görüşme
 * bitince yeniden başlat ya da yazılı sohbete dön. Açılınca odak görünüme geçer. Yazılı sohbetin turları arkada korunur. */
import { useEffect, useId, useRef } from "react"
import type { ReactNode } from "react"
import { MessageSquareTextIcon, MicIcon, PhoneOffIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@/components/ui/button"
import type { VoiceCall } from "./use-voice-call"
import { VoiceCallView } from "./voice-call-view"

export function VoiceStage({
  call,
  orb,
  note,
  label,
  onClose,
}: {
  call: VoiceCall
  orb?: ReactNode
  note?: string
  label?: string
  onClose: () => void
}) {
  const { t } = useTranslation()
  const { phase } = call
  const active = phase === "connecting" || phase === "live"
  const noteId = useId()
  const root = useRef<HTMLElement>(null)
  // Basılan düğme yazılı sohbetle birlikte kalktı: odak sayfanın başına düşmesin
  useEffect(() => root.current?.focus(), [])
  return (
    <section
      ref={root}
      tabIndex={-1}
      aria-label={label ?? t("Sesli görüşme")}
      className="flex flex-1 flex-col items-center gap-4 rounded-lg border bg-card px-4 py-6 outline-none"
    >
      <div className="flex w-full max-w-xl flex-col gap-4">
        <VoiceCallView call={call} orb={orb} />
      </div>
      <div className="mt-auto flex flex-wrap justify-center gap-2 pt-2">
        {active ? (
          <Button variant="outline" className="min-h-11 sm:min-h-9" onClick={onClose}>
            <PhoneOffIcon aria-hidden /> {t("Görüşmeyi bitir")}
          </Button>
        ) : (
          <>
            {/* Not düğmeden sonra geliyor: ekran okuyucu başlatmadan önce okusun */}
            <Button
              className="min-h-11 sm:min-h-9"
              aria-describedby={note ? noteId : undefined}
              onClick={() => void call.start()}
            >
              <MicIcon aria-hidden /> {phase === "ended" ? t("Yeniden başlat") : t("Görüşmeyi başlat")}
            </Button>
            <Button variant="outline" className="min-h-11 sm:min-h-9" onClick={onClose}>
              <MessageSquareTextIcon aria-hidden /> {t("Yazılı sohbete dön")}
            </Button>
          </>
        )}
      </div>
      {note && (
        <p id={noteId} className="max-w-xl text-center text-xs text-muted-foreground">
          {note}
        </p>
      )}
    </section>
  )
}
