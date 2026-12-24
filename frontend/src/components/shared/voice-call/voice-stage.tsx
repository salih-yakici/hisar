/** Sohbetin sesli görünümü (Playground, Sohbet): ortada küre (asistanın avatarıyla), durum, canlı yazı; görüşme
 * bitince yeniden başlat ya da yazılı sohbete dön. Açılınca odak görünüme geçer. Yazılı sohbetin turları arkada korunur.
 * `title` verilirse (Sohbet ekranı ve proje sayfası, GDS Kabul 1b) başlangıç ekranı ortalanır: simge, başlık, düğmeler
 * ve tam not alt alta; öteki aşamalar aynı kalır. */
import { useEffect, useId, useRef } from "react"
import type { ReactNode } from "react"
import { cn } from "cn"
import { AudioLinesIcon, MessageSquareTextIcon, MicIcon, PhoneOffIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { Button } from "@/components/ui/button"
import type { VoiceCall } from "./use-voice-call"
import { VoiceCallView } from "./voice-call-view"

export function VoiceStage({
  call,
  orb,
  note,
  title,
  label,
  onClose,
}: {
  call: VoiceCall
  orb?: ReactNode
  note?: string
  /** Ortalanmış başlangıç ekranının başlığı; verilmezse başlangıç ekranı da öteki aşamaların düzeninde (Dene) */
  title?: string
  label?: string
  onClose: () => void
}) {
  const { t } = useTranslation()
  const { phase } = call
  const active = phase === "connecting" || phase === "live"
  const intro = phase === "idle" ? title : undefined
  const noteId = useId()
  const root = useRef<HTMLElement>(null)
  // Basılan düğme yazılı sohbetle birlikte kalktı: odak sayfanın başına düşmesin
  useEffect(() => root.current?.focus(), [])
  // Hata iletisi ekranı uzatır: proje sayfasında dar ekranda not katlanmanın altında kalmasın
  const failed = !!intro && !!call.error
  useEffect(() => {
    if (failed) root.current?.scrollIntoView?.({ block: "nearest" })
  }, [failed])
  return (
    <section
      ref={root}
      tabIndex={-1}
      aria-label={label ?? t("Sesli görüşme")}
      className={cn(
        "flex flex-1 flex-col items-center gap-4 rounded-lg border bg-card px-4 py-6 outline-none",
        intro && "justify-center text-center"
      )}
    >
      <div className="flex w-full max-w-xl flex-col gap-4">
        {intro && (
          <>
            <span
              aria-hidden
              className={cn(
                "mx-auto grid size-20 shrink-0 place-items-center rounded-full bg-linear-135/srgb from-(--avatar-navy-from) to-(--avatar-navy-to) text-on-media sm:size-28",
                // Dar ekranda yer hata iletisinin ve notun: ikisi birlikte görünsün
                failed && "max-sm:hidden"
              )}
            >
              <AudioLinesIcon className="size-8 sm:size-11" />
            </span>
            <h2 className="text-xl font-semibold text-balance break-words">{intro}</h2>
          </>
        )}
        <VoiceCallView call={call} orb={orb} />
      </div>
      <div className={cn("flex flex-wrap justify-center gap-2", !intro && "mt-auto pt-2")}>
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
        <p id={noteId} className={cn("max-w-xl text-center text-muted-foreground", intro ? "text-label" : "text-xs")}>
          {note}
        </p>
      )}
    </section>
  )
}
