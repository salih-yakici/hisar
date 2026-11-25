import { AudioLinesIcon, DownloadIcon } from "lucide-react"
import { useEffect, useId, useState } from "react"
import { useTranslation } from "react-i18next"

import { Button } from "@/components/ui/button"
import { Label } from "@/components/ui/label"
import { NativeSelect } from "@/components/ui/native-select"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { PUBLIC_API_URL } from "@/lib/config"
import { k } from "@/lib/i18n"
import { speechExamples } from "../examples"
import { useReading, useSynthesize } from "../hooks/use-voice"
import type { Voice } from "../types"
import { CodeDialog } from "./code-dialog"
import { ReadingPreview } from "./reading-preview"
import { InlineError } from "@/components/shared/inline-error"
import { blobUrl } from "@/lib/download"
import { DEFAULT_VOICE } from "@/lib/voice"

// DZ6 (SON F1): İngilizce değer satırları eski değerlerin yanında; eski satırlar F3'te silinir
const GENDERS: Record<string, string> = { kadin: k("kadın"), erkek: k("erkek"), female: k("kadın"), male: k("erkek") }

const TAGS: Record<string, string> = {
  cagri_merkezi: k("Çağrı merkezi"),
  duyuru: k("Duyuru"),
  anlatim: k("Anlatım"),
  call_center: k("Çağrı merkezi"),
  announcement: k("Duyuru"),
  narration: k("Anlatım"),
}
const SAMPLE =
  "Merhaba, Fabreon destek hattına hoş geldiniz. Toplam tutar 1.254,15 TL; randevunuz 14 Kasım saat 09:30'da."

/** Seslendirme: metin, ses, hız, okunuş önizlemesi; sonuç oynatılır ve indirilir. Ton ayarı modelde yok. */
export function TtsPanel({ voices }: { voices: Voice[] }) {
  const { t } = useTranslation()
  const ids = { text: useId(), voice: useId(), speed: useId(), normalize: useId() }
  const [input, setInput] = useState(SAMPLE)
  const [voice, setVoice] = useState(voices[0]?.id ?? DEFAULT_VOICE)
  const [speed, setSpeed] = useState(1)
  const [normalize, setNormalize] = useState(true)
  const [audioUrl, setAudioUrl] = useState<string | null>(null)
  const reading = useReading(input, normalize)
  const synth = useSynthesize()
  const settings = { input, voice, speed, normalize }

  useEffect(() => () => void (audioUrl && URL.revokeObjectURL(audioUrl)), [audioUrl])

  const speak = () =>
    synth.mutate(settings, {
      onSuccess: (blob) => setAudioUrl(blobUrl(blob)),
    })

  const selected = voices.find((v) => v.id === voice)
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-2">
        <Label htmlFor={ids.text}>{t("Metin")}</Label>
        <Textarea
          id={ids.text}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          rows={5}
          maxLength={4000}
          placeholder={t("Seslendirilecek metni yaz…")}
        />
        <p className="text-xs text-muted-foreground tabular-nums">
          {t("{{count}} / 4000 karakter", { count: input.length })}
        </p>
      </div>

      {normalize && <ReadingPreview text={input} reading={reading.data} pending={reading.isFetching} />}

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="flex flex-col gap-2">
          <Label htmlFor={ids.voice}>{t("Ses")}</Label>
          <NativeSelect id={ids.voice} value={voice} onChange={(e) => setVoice(e.target.value)}>
            {voices.map((v) => (
              <option key={v.id} value={v.id}>
                {v.kind === "clone"
                  ? t("{{name}} (kurum sesi)", { name: v.name })
                  : v.gender
                    ? t("{{name}} ({{gender}})", { name: v.name, gender: t(GENDERS[v.gender] ?? v.gender) })
                    : v.name}
              </option>
            ))}
          </NativeSelect>
          {selected && (
            <p className="text-xs text-muted-foreground">
              {selected.kind === "clone"
                ? t("Rızası alınmış, onaylı kurum sesi")
                : selected.tags.map((tag) => t(TAGS[tag] ?? tag)).join(" · ")}
            </p>
          )}
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor={ids.speed}>{t("Hız: {{speed}}×", { speed: speed.toFixed(1) })}</Label>
          <input
            id={ids.speed}
            type="range"
            min={0.5}
            max={2}
            step={0.1}
            value={speed}
            onChange={(e) => setSpeed(Number(e.target.value))}
            className="h-9 accent-voice"
          />
          <p className="text-xs text-muted-foreground">{t("Ton ayarı bu ses modelinde yok.")}</p>
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor={ids.normalize}>{t("Türkçe okunuş")}</Label>
          <div className="flex h-9 items-center gap-2">
            <Switch id={ids.normalize} checked={normalize} onCheckedChange={setNormalize} />
          </div>
          <p className="text-xs text-muted-foreground">{t("Rakam, tutar, tarih ve kısaltmalar okunuşa çevrilir.")}</p>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Button
          onClick={speak}
          disabled={!input.trim() || synth.isPending}
          className="bg-voice text-voice-foreground hover:bg-voice/90"
        >
          <AudioLinesIcon aria-hidden />
          {synth.isPending ? t("Seslendiriliyor…") : t("Seslendir")}
        </Button>
        <CodeDialog examples={speechExamples(PUBLIC_API_URL, settings)} />
      </div>

      {synth.isError && <InlineError error={synth.error} />}
      {audioUrl && (
        <div className="flex flex-wrap items-center gap-3 rounded-md border p-3">
          <audio src={audioUrl} controls autoPlay className="w-full max-w-md" aria-label={t("Seslendirme")} />
          <Button variant="outline" asChild>
            <a href={audioUrl} download="hisar-ses.wav">
              <DownloadIcon aria-hidden />
              {t("İndir")}
            </a>
          </Button>
        </div>
      )}
    </div>
  )
}
