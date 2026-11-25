import { FileAudioIcon, UploadIcon } from "lucide-react"
import { useRef, useState } from "react"
import { useTranslation } from "react-i18next"

import { StatusBadge } from "@/components/shared/status-badge"
import { Button } from "@/components/ui/button"
import { cn } from "cn"
import { k } from "@/lib/i18n"
import { useDetectWatermark } from "../hooks/use-voice"
import type { Detection, DetectOrigin } from "../types"
import { SynthesisList } from "./synthesis-list"
import { InlineError } from "@/components/shared/inline-error"
import { formatSeconds } from "@/lib/format"
import { lookup } from "@/lib/lookup"

/** Tespit için gereken en kısa kayıt (saniye; sunucu da uygular). */
const DETECT_MIN_SECONDS = 2

const ORIGIN: Record<DetectOrigin, { label: string; tone: "success" | "warning" | "neutral"; text: string }> = {
  tenant: {
    label: k("Kurumunuzda üretildi"),
    tone: "success",
    text: k("Ses Fabreon filigranı taşıyor ve kurumunuzun koduyla eşleşiyor."),
  },
  other: {
    label: k("Başka bir kurumda üretildi"),
    tone: "warning",
    text: k("Ses Fabreon filigranı taşıyor ama kurumunuzun kodu değil: başka bir Fabreon kurumunda üretilmiş."),
  },
  unknown: {
    label: k("Filigran var, kurum okunamadı"),
    tone: "warning",
    text: k("Kayıt 2 saniyeden kısa olduğu için kurum kodu okunamadı. Daha uzun bir parça yükle."),
  },
  none: {
    label: k("Filigran bulunamadı"),
    tone: "neutral",
    text: k("Ses Fabreon'da üretilmemiş olabilir ya da filigranı silecek kadar işlenmiş olabilir."),
  },
}

const ACCEPT = "audio/*,.wav,.mp3,.flac,.ogg,.opus"

/** "Bu ses bizde mi üretildi?" (S4b): yüklenen sesteki Fabreon filigranı okunur; bu kurumunsa süresi yakın kayıtlar. */
export function DetectPanel() {
  const { t } = useTranslation()
  const input = useRef<HTMLInputElement>(null)
  const [fileName, setFileName] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const job = useDetectWatermark()

  const send = (file: File | undefined) => {
    if (!file) return
    setFileName(file.name)
    job.mutate(file)
  }

  return (
    <div className="flex flex-col gap-5 rounded-xl border border-t-4 border-t-voice bg-card p-5 sm:p-6">
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragging(false)
          send(e.dataTransfer.files[0])
        }}
        className={cn(
          "flex flex-col items-center gap-3 rounded-lg border border-dashed p-6 text-center",
          dragging && "border-voice bg-voice/5"
        )}
      >
        <FileAudioIcon aria-hidden className="size-8 text-muted-foreground" />
        <p className="text-sm text-muted-foreground">
          {t("Ses dosyasını buraya bırak ya da seç. WAV, MP3, FLAC ya da OGG; en az {{min}} saniye.", {
            min: DETECT_MIN_SECONDS,
          })}
        </p>
        <Button
          onClick={() => input.current?.click()}
          disabled={job.isPending}
          className="bg-voice text-voice-foreground hover:bg-voice/90"
        >
          <UploadIcon aria-hidden />
          {t("Dosya seç")}
        </Button>
        <input
          ref={input}
          type="file"
          accept={ACCEPT}
          className="sr-only"
          aria-label={t("Denetlenecek ses dosyası")}
          onChange={(e) => {
            send(e.target.files?.[0])
            e.target.value = ""
          }}
        />
      </div>

      <div aria-live="polite" aria-busy={job.isPending}>
        {job.isPending && (
          <p className="text-sm text-muted-foreground">{t("{{name}} denetleniyor…", { name: fileName })}</p>
        )}
        {job.isError && <InlineError error={job.error} />}
        {!job.isPending && job.data && <Result value={job.data} fileName={fileName} />}
      </div>

      <p className="text-xs text-muted-foreground">
        {t(
          "Fabreon her seslendirmeye duyulmayan bir filigran ekler. Filigran kanıt değil, izdir: sıkıştırma ve telefon hattından geçer ama ağır işlenmiş seste kaybolabilir; kurum kodu kısa olduğundan nadiren başka bir kurumla çakışabilir."
        )}
      </p>
    </div>
  )
}

function Result({ value, fileName }: { value: Detection; fileName: string | null }) {
  const { t } = useTranslation()
  const origin = lookup(ORIGIN, value.origin) ?? ORIGIN.none
  return (
    <div className="flex flex-col gap-3">
      <p className="flex flex-wrap items-center gap-2">
        <StatusBadge tone={origin.tone}>{t(origin.label)}</StatusBadge>
        {fileName && <span className="text-sm break-all text-muted-foreground">{fileName}</span>}
      </p>
      <p className="text-sm">{t(origin.text)}</p>
      {value.watermarked && (
        <p className="text-sm text-muted-foreground tabular-nums">
          {t("Sesin %{{share}} kadarında filigran bulundu; kayıt {{seconds}} sn.", {
            share: Math.round(value.probability * 100),
            seconds: formatSeconds(value.duration_ms),
          })}
        </p>
      )}
      {value.origin === "tenant" &&
        (value.matches.length > 0 ? (
          <div className="flex flex-col gap-2">
            <h3 className="text-sm font-medium">{t("Süresi yakın seslendirmeler")}</h3>
            <SynthesisList items={value.matches} />
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">
            {t("Süresi yakın seslendirme kaydı yok; kayıt saklama süresini geçmiş ya da ses kırpılmış olabilir.")}
          </p>
        ))}
    </div>
  )
}
