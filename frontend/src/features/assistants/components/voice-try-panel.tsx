/** Sesli dene (SES S6, ADR-089): asistanla mikrofondan konuşma — canlı yazı, tur başına STT / LLM / TTS ms, araya
 * girme. Yayındaki sürüm ve ses kanalı ayarları geçerli; görüşme metni saklanmaz. */
import { useEffect, useRef, useState } from "react"
import { MicIcon, PhoneOffIcon } from "lucide-react"
import { useTranslation } from "react-i18next"
import { PipecatClient } from "@pipecat-ai/client-js"
import { Button } from "@/components/ui/button"
import { errorMessage, messageForCode } from "@/lib/errors"
import { HisarVoiceTransport, VoiceCallError } from "@/lib/voice-call/transport"
import { useVoiceSession } from "../hooks/use-assistants"
import type { Assistant } from "../types"
import {
  appendLine,
  botSegmentText,
  closeCodeOf,
  closeMessage,
  mergeMetrics,
  serviceErrorCode,
  type Line,
  type TurnMetrics,
} from "../voice-try"

type Phase = "idle" | "connecting" | "live" | "ended"
type Speaker = "none" | "user" | "bot"

export function VoiceTryPanel({ assistant }: { assistant: Assistant }) {
  const { t } = useTranslation()
  const session = useVoiceSession()
  const client = useRef<PipecatClient | null>(null)
  const botSpeaking = useRef(false)
  const segments = useRef(new Set<number>())
  const [phase, setPhase] = useState<Phase>("idle")
  const [speaker, setSpeaker] = useState<Speaker>("none")
  const [lines, setLines] = useState<Line[]>([])
  const [metrics, setMetrics] = useState<TurnMetrics>({})
  const [interruptions, setInterruptions] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const published = assistant.published_version != null

  useEffect(() => () => void client.current?.disconnect(), [])

  async function start() {
    setError(null)
    setLines([])
    setMetrics({})
    setInterruptions(0)
    segments.current = new Set()
    setPhase("connecting")
    try {
      const pc = new PipecatClient({
        transport: new HisarVoiceTransport(),
        enableMic: true,
        enableCam: false,
        callbacks: {
          onUserStartedSpeaking: () => {
            if (botSpeaking.current) setInterruptions((n) => n + 1)
            setSpeaker("user")
          },
          onUserStoppedSpeaking: () => setSpeaker("none"),
          onBotStartedSpeaking: () => {
            botSpeaking.current = true
            setSpeaker("bot")
          },
          onBotStoppedSpeaking: () => {
            botSpeaking.current = false
            setSpeaker("none")
          },
          onUserTranscript: (d) => d.final && setLines((l) => appendLine(l, "user", d.text)),
          onBotOutput: (d) => {
            const text = botSegmentText(d, segments.current)
            if (text) setLines((l) => appendLine(l, "bot", text))
          },
          onMetrics: (d) => setMetrics((m) => mergeMetrics(m, d)),
          onError: (m) => {
            const raw = (m.data as { error?: string } | undefined)?.error
            const code = closeCodeOf(raw)
            const service = serviceErrorCode(raw)
            if (code !== undefined) setError(t(closeMessage(code)))
            else if (service) setError(messageForCode(service))
          },
          onDisconnected: () => {
            botSpeaking.current = false
            setSpeaker("none")
            setPhase("ended")
          },
        },
      })
      client.current = pc
      // Mikrofon izni bilet alınmadan önce: izin penceresi beklerken 60 sn'lik bilet dolmasın. Ayrıca connect()
      // kendi çağırdığı initDevices hatasını yutuyor; açık çağrıda hata buraya düşer (client-js 1.15).
      await pc.initDevices()
      const ticket = await session.mutateAsync(assistant.id)
      const origin = window.location.origin.replace(/^http/, "ws")
      await pc.connect({ url: `${origin}${ticket.path}?t=${encodeURIComponent(ticket.token)}` })
      setPhase("live")
    } catch (e) {
      await client.current?.disconnect().catch(() => undefined)
      client.current = null
      setPhase("idle")
      if (e instanceof VoiceCallError) {
        setError(
          e.reason === "mic_denied"
            ? t("Mikrofon izni verilmedi. Adres çubuğundaki simgeden izin ver ve tekrar dene.")
            : e.reason === "mic_unavailable"
              ? t("Mikrofon bulunamadı. Bir mikrofon bağlayıp tekrar dene.")
              : t(closeMessage(e.closeCode))
        )
      } else setError(errorMessage(e))
    }
  }

  async function end() {
    await client.current?.disconnect()
    client.current = null
  }

  const status =
    phase === "connecting"
      ? t("Bağlanıyor…")
      : phase === "live"
        ? speaker === "bot"
          ? t("Asistan konuşuyor")
          : speaker === "user"
            ? t("Seni dinliyor")
            : t("Konuşabilirsin")
        : phase === "ended"
          ? t("Görüşme bitti")
          : null

  return (
    <div className="flex flex-col gap-4 rounded-lg border p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-1">
          <h3 className="text-sm font-medium">{t("Sesli dene")}</h3>
          <p className="text-[13px] break-words text-muted-foreground">
            {published
              ? t(
                  "Mikrofonla yayındaki sürümle konuş. Ses kanalı ayarları (ses, karşılama, sessizlikte kapanma) geçerli; görüşme metni ve ses saklanmaz."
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

      {error && (
        <p
          role="alert"
          className="rounded-md border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive"
        >
          {error}
        </p>
      )}

      {status && (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px] text-muted-foreground">
          <span className="flex items-center gap-2" aria-live="polite">
            <span
              aria-hidden
              className={`size-2 rounded-full ${phase === "live" ? (speaker === "none" ? "bg-voice" : "bg-voice motion-safe:animate-pulse") : "bg-muted-foreground/40"}`}
            />
            {status}
          </span>
          {interruptions > 0 && <span>{t("Araya girme: {{count}}", { count: interruptions })}</span>}
        </div>
      )}

      {(metrics.stt !== undefined || metrics.llm !== undefined || metrics.tts !== undefined) && (
        <dl className="grid grid-cols-3 gap-2 text-center" aria-label={t("Son turun süreleri")}>
          {(
            [
              ["stt", t("Yazıya dökme")],
              ["llm", t("Yanıtın ilk parçası")],
              ["tts", t("İlk ses")],
            ] as const
          ).map(([key, label]) => (
            <div key={key} className="rounded-md bg-muted/50 p-2">
              <dt className="text-[12px] text-muted-foreground">{label}</dt>
              <dd className="font-mono text-sm tabular-nums">
                {metrics[key] !== undefined ? t("{{ms}} ms", { ms: metrics[key].toLocaleString("tr-TR") }) : "—"}
              </dd>
            </div>
          ))}
        </dl>
      )}

      {lines.length > 0 && (
        <ol className="flex max-h-80 flex-col gap-2 overflow-y-auto" aria-label={t("Görüşmenin yazısı")}>
          {lines.map((l, i) => (
            <li
              key={i}
              className={`max-w-[85%] rounded-lg px-3 py-2 text-sm break-words ${l.who === "user" ? "self-end bg-primary text-primary-foreground" : "self-start bg-muted"}`}
            >
              <span className="sr-only">{l.who === "user" ? t("Sen: ") : t("Asistan: ")}</span>
              {l.text}
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}
