/** Mikrofonla yazdırma (GSA Kabul 4): kayıt → `POST /voice/transcriptions` → metin yazma alanına eklenir, gönderilmez.
 * Ses ve döküm saklanmaz (uç kaydetmez); kurum sözlüğü sunucuda istem olarak eklenir. Tarayıcının MediaRecorder'ı
 * yoksa düğme yok; mikrofon izni reddedilirse ne yapılacağını söyleyen mesaj. Düğme alt çubukta, kayıt şeridi yazı
 * kutusunun üstünde: ikisi çağırana (`children`) verilir; yazdırma kapalı sohbette bileşen hiç kurulmaz. */
import { useRef, useState, type ReactNode } from "react"
import { MicIcon } from "lucide-react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { errorMessage } from "@/lib/errors"
import { formatClock } from "@/lib/format"
import { useTranscribe } from "@/lib/speech/hooks"
import { useRecorder } from "@/lib/speech/use-recorder"

/** Tek yazdırmanın en uzun kaydı (saniye); dolunca kayıt kendiliğinden biter ve yazıya dökülür. */
const DICTATION_MAX_SECONDS = 180

export interface DictationParts {
  button: ReactNode
  strip: ReactNode
}

export function Dictation({
  disabled,
  onText,
  children,
}: {
  disabled: boolean
  /** Dökülen metin; çağıran yazma alanına ekler */
  onText: (text: string) => void
  children: (parts: DictationParts) => ReactNode
}) {
  const { t, i18n } = useTranslation()
  const recorder = useRecorder(DICTATION_MAX_SECONDS)
  const cancelled = useRef(false)
  const [problem, setProblem] = useState<string | null>(null)
  const job = useTranscribe()

  if (recorder.state === "unsupported") return children({ button: null, strip: null })

  const recording = recorder.state === "recording"
  const start = () => {
    cancelled.current = false
    setProblem(null)
    void recorder.start((blob) => {
      if (cancelled.current) return
      const file = new File([blob], "yazdirma.webm", { type: blob.type || "audio/webm" })
      job.mutate(
        { file, language: i18n.resolvedLanguage ?? "", prompt: "" },
        {
          onSuccess: (r) => {
            const text = r.text.trim()
            if (text) onText(text)
            else setProblem(t("Konuşma anlaşılamadı. Mikrofona yakın konuşup yeniden dene."))
          },
          onError: (error) => setProblem(errorMessage(error)),
        }
      )
    })
  }
  const cancel = () => {
    cancelled.current = true
    recorder.stop()
  }

  const button = (
    <Button
      type="button"
      variant={recording ? "destructive" : "outline"}
      size="icon"
      className="size-11 sm:size-9"
      aria-label={t("Konuşarak yaz")}
      aria-pressed={recording}
      title={t("Konuşarak yaz: söylediğin yazıya dökülür, gönderilmeden önce düzeltebilirsin")}
      disabled={disabled || job.isPending}
      onClick={recording ? recorder.stop : start}
    >
      <MicIcon aria-hidden />
    </Button>
  )

  const strip = recording ? (
    <div className="flex flex-wrap items-center gap-2 rounded-md bg-destructive/10 px-3 py-2 text-label text-destructive">
      <span aria-hidden className="size-2.5 shrink-0 rounded-full bg-destructive motion-safe:animate-pulse" />
      {/* Süre her saniye değişir: canlı bölgenin dışında, ekran okuyucu yalnızca başlangıcı duyurur */}
      <span aria-hidden className="tabular-nums">
        {formatClock(recorder.seconds)}
      </span>
      <span role="status" className="min-w-0 flex-1">
        {t("Dinliyorum… Bitince yazıya dökülüp buraya eklenir, kendiliğinden gönderilmez.")}
      </span>
      <Button type="button" variant="outline" size="sm" onClick={cancel}>
        {t("İptal")}
      </Button>
      <Button type="button" variant="destructive" size="sm" onClick={recorder.stop}>
        {t("Bitir")}
      </Button>
    </div>
  ) : job.isPending ? (
    <p role="status" className="text-label text-muted-foreground">
      {t("Yazıya dökülüyor…")}
    </p>
  ) : recorder.state === "denied" || problem ? (
    <p role="alert" className="text-label text-destructive">
      {recorder.state === "denied"
        ? t("Mikrofon izni verilmedi. Tarayıcının adres çubuğundaki simgeden mikrofona izin verip yeniden dene.")
        : problem}
    </p>
  ) : null

  return children({ button, strip })
}
