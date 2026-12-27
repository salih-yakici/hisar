/** Sesli görüşme (SES S6, ADR-089): mikrofon → voice-agent görüşmesinin durumu — kim konuşuyor, canlı yazı, tur
 * süreleri, araya girme, hata. Bilet alma dışarıdan verilir (sihirbaz, Playground, Sohbet aynı hook'u kullanır);
 * görüşme metni saklanmaz. */
import { useEffect, useRef, useState, type RefObject } from "react"
import { useTranslation } from "react-i18next"
import { PipecatClient } from "@pipecat-ai/client-js"
import { errorMessage, messageForCode } from "@/lib/errors"
import { isRecord } from "@/lib/lookup"
import {
  appendLine,
  botSegmentText,
  closeCodeOf,
  closeMessage,
  mergeMetrics,
  nextVoiceRun,
  serviceErrorCode,
  VOICE_RUN_IDLE,
  type Line,
  type TurnMetrics,
  type VoiceRun,
} from "@/lib/voice-call/state"
import { HisarVoiceTransport, VoiceCallError, type VoiceTicket } from "@/lib/voice-call/transport"

type VoicePhase = "idle" | "connecting" | "live" | "ended"
type VoiceSpeaker = "none" | "user" | "bot"

/** Anlık ses seviyeleri (0…1): kullanıcının mikrofonu ve çalan asistan sesi. Ref: saniyede onlarca güncelleme
 * React'i yeniden çizdirmez; animasyon kendi karesinde okur. */
type VoiceLevels = { user: number; bot: number }

export type VoiceCall = {
  phase: VoicePhase
  speaker: VoiceSpeaker
  lines: Line[]
  metrics: TurnMetrics
  interruptions: number
  error: string | null
  levels: RefObject<VoiceLevels>
  start: () => Promise<void>
  end: () => Promise<void>
  /** Boşta ekranına döner: önceki görüşmenin yazısı ve hatası silinir */
  reset: () => void
}

/** `onRun`: koşu olayları (adımlar, cevabın kaynakları) — Playground çalışma paneli; verilmezse yok sayılır. */
export function useVoiceCall(startSession: () => Promise<VoiceTicket>, onRun?: (run: VoiceRun) => void): VoiceCall {
  const { t } = useTranslation()
  const client = useRef<PipecatClient | null>(null)
  const botSpeaking = useRef(false)
  const segments = useRef(new Set<number>())
  const levels = useRef<VoiceLevels>({ user: 0, bot: 0 })
  const run = useRef<VoiceRun>(VOICE_RUN_IDLE)
  const runListener = useRef(onRun)
  useEffect(() => {
    runListener.current = onRun
  }, [onRun])
  const [phase, setPhase] = useState<VoicePhase>("idle")
  const [speaker, setSpeaker] = useState<VoiceSpeaker>("none")
  const [lines, setLines] = useState<Line[]>([])
  const [metrics, setMetrics] = useState<TurnMetrics>({})
  const [interruptions, setInterruptions] = useState(0)
  const [error, setError] = useState<string | null>(null)

  // Bitirilen, sıfırlanan ya da ekranı kapanan deneme geçersizdir: izin penceresi beklerken vazgeçildiyse izin sonradan
  // verilse de mikrofon açık kalmaz, bilet istenmez, ekranın durumu değişmez
  const attempt = useRef(0)

  useEffect(
    () => () => {
      attempt.current += 1
      void client.current?.disconnect()
    },
    []
  )

  function clear() {
    setError(null)
    setLines([])
    setMetrics({})
    setInterruptions(0)
    segments.current = new Set()
    run.current = VOICE_RUN_IDLE
  }

  function reset() {
    attempt.current += 1
    clear()
    setPhase("idle")
  }

  function settle() {
    botSpeaking.current = false
    levels.current = { user: 0, bot: 0 }
    setSpeaker("none")
    setPhase("ended")
  }

  async function start() {
    clear()
    setPhase("connecting")
    const mine = (attempt.current += 1)
    const dropped = () => attempt.current !== mine
    let pc: PipecatClient | null = null
    try {
      pc = new PipecatClient({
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
          onLocalAudioLevel: (level) => (levels.current.user = level),
          onRemoteAudioLevel: (level) => (levels.current.bot = level),
          onMetrics: (d) => setMetrics((m) => mergeMetrics(m, d)),
          onServerMessage: (data) => {
            const next = nextVoiceRun(run.current, data)
            if (!next) return
            run.current = next
            runListener.current?.(next)
          },
          onError: (m) => {
            const raw = isRecord(m.data) && typeof m.data.error === "string" ? m.data.error : undefined
            const code = closeCodeOf(raw)
            const service = serviceErrorCode(raw)
            if (code !== undefined) setError(t(closeMessage(code)))
            else if (service) setError(messageForCode(service))
          },
          onDisconnected: () => {
            if (!dropped()) settle()
          },
        },
      })
      client.current = pc
      // Mikrofon izni bilet alınmadan önce: izin penceresi beklerken 60 sn'lik bilet dolmasın. Ayrıca connect()
      // kendi çağırdığı initDevices hatasını yutuyor; açık çağrıda hata buraya düşer (client-js 1.15).
      await pc.initDevices()
      if (dropped()) return void (await pc.disconnect())
      const ticket = await startSession()
      if (dropped()) return void (await pc.disconnect())
      const origin = window.location.origin.replace(/^http/, "ws")
      await pc.connect({ url: `${origin}${ticket.path}?t=${encodeURIComponent(ticket.token)}` })
      if (dropped()) return void (await pc.disconnect())
      setPhase("live")
    } catch (e) {
      if (dropped()) return void (await pc?.disconnect().catch(() => undefined))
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
    // Önce geçersiz: izin tam kapanırken verilirse de bilet istenmez. "Görüşme bitti" bu yüzden burada yazılır
    attempt.current += 1
    if (!client.current) return
    await client.current.disconnect()
    client.current = null
    settle()
  }

  return { phase, speaker, lines, metrics, interruptions, error, levels, start, end, reset }
}
