import { MicIcon, SquareIcon, UploadIcon } from "lucide-react"
import { useId, useRef, useState } from "react"
import { useTranslation } from "react-i18next"

import { CopyButton } from "@/components/shared/copy-button"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { NativeSelect } from "@/components/ui/native-select"
import { PUBLIC_API_URL } from "@/lib/config"
import { transcriptionExample } from "@/lib/api-examples/audio"
import { MODEL_PLACEHOLDER } from "@/lib/api-examples/snippet"
import { useModelNames } from "@/lib/models/hooks"
import { useRecorder } from "@/lib/speech/use-recorder"
import { useTranscribe } from "../hooks/use-voice"
import type { TranscriptSegment } from "@/lib/speech/api"
import { recordingToWav } from "../wav"
import { CodeDialog } from "./code-dialog"
import { InlineError } from "@/components/shared/inline-error"
import { formatClock } from "@/lib/format"

/** Whisper'ın segment log-olasılığı → güven (0–1). */
export const confidence = (segment: TranscriptSegment) =>
  segment.avg_logprob == null ? null : Math.min(1, Math.max(0, Math.exp(segment.avg_logprob)))

/** Yazıya dökme: mikrofon ya da dosya; sonuçta metin, segment zamanları ve güven. */
export function SttPanel() {
  const { t } = useTranslation()
  const names = useModelNames()
  const ids = { language: useId(), prompt: useId(), file: useId() }
  const [language, setLanguage] = useState("tr")
  const [prompt, setPrompt] = useState("")
  const [preparing, setPreparing] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  const recorder = useRecorder()
  const job = useTranscribe()

  const send = (file: File) => job.mutate({ file, language, prompt })

  const onRecorded = async (blob: Blob) => {
    setPreparing(true)
    try {
      send(await recordingToWav(blob))
    } catch {
      // Tarayıcı kaydı çözemezse ham kayıt gönderilir; sunucu çözemezse hatası gösterilir
      send(new File([blob], "kayit.webm", { type: blob.type || "audio/webm" }))
    } finally {
      setPreparing(false)
    }
  }

  const busy = job.isPending || preparing
  const result = job.data
  return (
    <div className="flex flex-col gap-5">
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-2">
          <Label htmlFor={ids.language}>{t("Dil")}</Label>
          <NativeSelect id={ids.language} value={language} onChange={(e) => setLanguage(e.target.value)}>
            <option value="tr">{t("Türkçe")}</option>
            <option value="en">{t("İngilizce")}</option>
            <option value="">{t("Kendisi algılasın")}</option>
          </NativeSelect>
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor={ids.prompt}>{t("Yazım ipucu (isteğe bağlı)")}</Label>
          <Input
            id={ids.prompt}
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            maxLength={1000}
            placeholder={t("ör. KVKK, SGK, ürün adları")}
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {recorder.state === "recording" ? (
          <Button onClick={recorder.stop} className="bg-voice text-voice-foreground hover:bg-voice/90">
            <SquareIcon aria-hidden />
            {t("Kaydı bitir ({{time}})", { time: formatClock(recorder.seconds) })}
          </Button>
        ) : (
          <Button
            onClick={() => void recorder.start((blob) => void onRecorded(blob))}
            disabled={busy || recorder.state === "unsupported"}
            className="bg-voice text-voice-foreground hover:bg-voice/90"
          >
            <MicIcon aria-hidden />
            {t("Mikrofonla konuş")}
          </Button>
        )}
        <Button variant="outline" onClick={() => fileInput.current?.click()} disabled={busy}>
          <UploadIcon aria-hidden />
          {t("Dosya yükle")}
        </Button>
        <input
          ref={fileInput}
          id={ids.file}
          type="file"
          accept="audio/*,.wav,.mp3,.flac,.m4a,.ogg,.webm"
          className="sr-only"
          aria-label={t("Ses dosyası seç")}
          onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) send(file)
            e.target.value = ""
          }}
        />
        <CodeDialog
          examples={transcriptionExample(PUBLIC_API_URL, names.stt ?? MODEL_PLACEHOLDER, {
            language,
            prompt: prompt.trim(),
            verbose: true,
          })}
        />
      </div>
      {recorder.state === "denied" && (
        <InlineError>
          {t("Mikrofon izni verilmedi. Tarayıcının adres çubuğundan izin verip tekrar dene ya da dosya yükle.")}
        </InlineError>
      )}
      {recorder.state === "unsupported" && (
        <p className="text-sm text-muted-foreground">{t("Bu tarayıcı kayıt desteklemiyor; dosya yükleyebilirsin.")}</p>
      )}

      <div aria-live="polite" aria-busy={busy}>
        {busy && <p className="text-sm text-muted-foreground">{t("Yazıya dökülüyor…")}</p>}
        {job.isError && <InlineError error={job.error} />}
        {!busy && !result && !job.isError && (
          <p className="rounded-md border border-dashed p-4 text-sm text-muted-foreground">
            {t("Mikrofonla konuş ya da bir kayıt yükle; metin, zaman aralıkları ve güven burada görünür.")}
          </p>
        )}
        {!busy && result && (
          <div className="flex flex-col gap-4">
            <div className="flex flex-col gap-2 rounded-md border p-4">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-medium">{t("Metin")}</h3>
                <CopyButton value={result.text} />
              </div>
              <p className="leading-relaxed break-words">{result.text || t("Konuşma algılanmadı.")}</p>
            </div>
            {!!result.segments?.length && (
              <ol className="flex flex-col divide-y rounded-md border">
                {result.segments.map((s) => {
                  const c = confidence(s)
                  return (
                    <li key={s.id} className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-baseline gap-3 px-4 py-2">
                      <span className="font-mono text-xs text-muted-foreground tabular-nums">
                        {formatClock(s.start)}–{formatClock(s.end)}
                      </span>
                      <span className="break-words">{s.text.trim()}</span>
                      {c != null && (
                        <Badge variant="secondary" className="tabular-nums" title={t("Güven")}>
                          {t("%{{value}}", { value: Math.round(c * 100) })}
                        </Badge>
                      )}
                    </li>
                  )
                })}
              </ol>
            )}
            <p className="text-xs text-muted-foreground">
              {t("Güven, modelin her parça için verdiği olasılıktan hesaplanır. Konuşmacı ayrımı sonraki aşamada.")}
            </p>
          </div>
        )}
      </div>
    </div>
  )
}
