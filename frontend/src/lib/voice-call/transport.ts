/**
 * Hisar sesli görüşme taşıyıcısı (SES S6, ADR-089 eki): `@pipecat-ai/client-js`'in `Transport` arayüzü, WebSocket +
 * Pipecat protobuf çerçeveleri. Pipecat'in kendi WebSocket taşıyıcısı mikrofonu Daily SDK'sıyla açtığı (dış CDN'den kod
 * yükler) ya da worklet'i blob: adresinden yüklediği (CSP gevşer) için kendi ince taşıyıcımız (TL kararı 2026-11-09).
 *
 * Mikrofon: yankı engelleme, gürültü bastırma, otomatik kazanç açık; worklet portalın kökeninden
 * (`/voice-call/mic-worklet.js`), 16 kHz 20 ms parçalar. Asistan sesi: gelen PCM sırayla çalınır; araya girilince
 * (sunucunun `interruption` çerçevesi) kuyruk boşaltılır. Bilet URL'de (`?t=`), tek kullanımlık.
 */
import { RTVIError, RTVIMessage, Transport, UnsupportedFeatureError } from "@pipecat-ai/client-js"
import type { MediaSupport, Participant, PipecatClientOptions, Tracks, TransportState } from "@pipecat-ai/client-js"

import { decodeFrame, encodeAudio, encodeMessage } from "./frames"
import { levelOf } from "./level"
import { pcmToFloat } from "./pcm"
import { isRecord } from "@/lib/lookup"
import { SPEECH_SAMPLE_RATE } from "@/lib/voice"

const WORKLET_URL = "/voice-call/mic-worklet.js"

export class VoiceCallError extends RTVIError {
  readonly reason: "mic_denied" | "mic_unavailable" | "closed"
  readonly closeCode?: number
  constructor(reason: "mic_denied" | "mic_unavailable" | "closed", closeCode?: number) {
    super(reason)
    this.reason = reason
    this.closeCode = closeCode
  }
}

/** Gelen PCM'i (16 bit, tek kanal) aralıksız sırayla çalar; `flush` çalan ve bekleyeni durdurur. */
class Player {
  private ctx: AudioContext | null = null
  private analyser: AnalyserNode | null = null
  private probe = new Float32Array(512)
  private next = 0
  private readonly playing = new Set<AudioBufferSourceNode>()

  async start() {
    this.ctx = new AudioContext()
    if (this.ctx.state === "suspended") await this.ctx.resume()
    // Çalan sesin seviyesi (animasyon): kaynaklar çözümleyiciden hoparlöre
    this.analyser = this.ctx.createAnalyser()
    this.analyser.fftSize = this.probe.length
    this.analyser.connect(this.ctx.destination)
  }

  /** Şu an çalan sesin seviyesi (0…1). */
  level(): number {
    if (!this.analyser) return 0
    this.analyser.getFloatTimeDomainData(this.probe)
    return levelOf(this.probe)
  }

  enqueue(pcm: Uint8Array, sampleRate: number) {
    const ctx = this.ctx
    if (!ctx || pcm.byteLength < 2) return
    const samples = pcmToFloat(pcm)
    const buffer = ctx.createBuffer(1, samples.length, sampleRate)
    buffer.copyToChannel(samples, 0)
    const source = ctx.createBufferSource()
    source.buffer = buffer
    source.connect(this.analyser ?? ctx.destination)
    this.next = Math.max(this.next, ctx.currentTime + 0.02)
    source.start(this.next)
    this.next += buffer.duration
    this.playing.add(source)
    source.onended = () => this.playing.delete(source)
  }

  flush() {
    for (const s of this.playing) {
      try {
        s.stop()
      } catch {
        // zaten bitmiş
      }
    }
    this.playing.clear()
    this.next = 0
  }

  async stop() {
    this.flush()
    this.analyser = null
    await this.ctx?.close()
    this.ctx = null
  }
}

const BOT: Participant = { id: "bot", name: "bot", local: false }
const LEVEL_MS = 50

type VoiceConnectParams = { url: string }

/** Portalın görüşme bileti (`POST /voice/agent/sessions`): tek kullanımlık bilet ve WebSocket yolu. */
export type VoiceTicket = { token: string; path: string }

export class HisarVoiceTransport extends Transport {
  private ws: WebSocket | null = null
  private stream: MediaStream | null = null
  private micCtx: AudioContext | null = null
  private node: AudioWorkletNode | null = null
  private readonly player = new Player()
  private micOn = true
  private levelTimer: ReturnType<typeof setInterval> | null = null

  constructor() {
    super()
    this._state = "disconnected"
  }

  initialize(options: PipecatClientOptions, messageHandler: (ev: RTVIMessage) => void): void {
    this._options = options
    this._callbacks = options.callbacks ?? {}
    this._onMessage = messageHandler
    this.state = "disconnected"
  }

  async initDevices(): Promise<void> {
    this.state = "initializing"
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
      })
    } catch (e) {
      this.state = "error"
      const denied = e instanceof DOMException && (e.name === "NotAllowedError" || e.name === "SecurityError")
      throw new VoiceCallError(denied ? "mic_denied" : "mic_unavailable")
    }
    const track = this.stream.getAudioTracks()[0]
    const deviceId = track?.getSettings().deviceId ?? ""
    const label = track?.label ?? ""
    const mic: MediaDeviceInfo = {
      deviceId,
      groupId: "",
      kind: "audioinput",
      label,
      toJSON: () => ({ deviceId, groupId: "", kind: "audioinput", label }),
    }
    this._callbacks.onMicUpdated?.(mic)
    this.state = "initialized"
  }

  _validateConnectionParams(connectParams?: unknown): VoiceConnectParams {
    const url = isRecord(connectParams) ? connectParams.url : undefined
    if (typeof url !== "string" || !/^wss?:\/\//.test(url)) throw new RTVIError("Geçersiz bağlantı adresi")
    return { url }
  }

  async _connect(connectParams?: unknown): Promise<void> {
    const { url } = this._validateConnectionParams(connectParams)
    this.state = "connecting"
    await this.player.start()
    await this.startMic()
    const ws = new WebSocket(url)
    ws.binaryType = "arraybuffer"
    this.ws = ws
    await new Promise<void>((resolve, reject) => {
      ws.onopen = () => resolve()
      ws.onerror = () => reject(new VoiceCallError("closed"))
      ws.onclose = (ev) => reject(new VoiceCallError("closed", ev.code))
    })
    ws.onmessage = (ev) => this.receive(ev.data)
    ws.onerror = null
    ws.onclose = (ev) => void this.closed(ev.code)
    // Seviyeler client-js'in kendi olaylarıyla (onLocalAudioLevel / onRemoteAudioLevel): animasyon
    this.levelTimer = setInterval(() => this._callbacks.onRemoteAudioLevel?.(this.player.level(), BOT), LEVEL_MS)
    this.state = "connected"
    this._callbacks.onConnected?.()
  }

  async _disconnect(): Promise<void> {
    this.state = "disconnecting"
    const ws = this.ws
    this.ws = null
    if (ws) {
      ws.onclose = null
      ws.close(1000)
    }
    await this.release()
    this.state = "disconnected"
    this._callbacks.onDisconnected?.()
  }

  sendReadyMessage(): void {
    this.state = "ready"
    this.sendMessage(RTVIMessage.clientReady())
  }

  sendMessage(message: RTVIMessage): void {
    this.send(encodeMessage(message))
  }

  get state(): TransportState {
    return this._state
  }

  set state(state: TransportState) {
    if (this._state === state) return
    this._state = state
    this._callbacks?.onTransportStateChanged?.(state)
  }

  async getAllMics(): Promise<MediaDeviceInfo[]> {
    return (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === "audioinput")
  }
  async getAllCams(): Promise<MediaDeviceInfo[]> {
    return []
  }
  async getAllSpeakers(): Promise<MediaDeviceInfo[]> {
    return []
  }
  updateMic(): void {}
  updateCam(): void {}
  updateSpeaker(): void {}
  get selectedMic(): MediaDeviceInfo | Record<string, never> {
    return {}
  }
  get selectedCam(): Record<string, never> {
    return {}
  }
  get selectedSpeaker(): Record<string, never> {
    return {}
  }
  enableMic(enable: boolean): void {
    this.micOn = enable
    this.stream?.getAudioTracks().forEach((t) => (t.enabled = enable))
  }
  get isMicEnabled(): boolean {
    return this.micOn
  }
  enableCam(): void {
    throw new UnsupportedFeatureError("enableCam", "HisarVoiceTransport", "Görüntü yok")
  }
  enableScreenShare(): void {
    throw new UnsupportedFeatureError("enableScreenShare", "HisarVoiceTransport", "Ekran paylaşımı yok")
  }
  get isCamEnabled(): boolean {
    return false
  }
  get isSharingScreen(): boolean {
    return false
  }
  get mediaSupport(): MediaSupport {
    return { mic: true, botAudio: true, cam: false, screenShare: false, botVideo: false }
  }
  tracks(): Tracks {
    return { local: { audio: this.stream?.getAudioTracks()[0] } }
  }

  private async startMic() {
    if (!this.stream) await this.initDevices()
    const ctx = new AudioContext()
    await ctx.audioWorklet.addModule(WORKLET_URL)
    const node = new AudioWorkletNode(ctx, "hisar-mic")
    node.port.onmessage = (ev: MessageEvent<ArrayBuffer>) => {
      if (this._state !== "ready" || !this.micOn) return
      this.send(encodeAudio(ev.data, SPEECH_SAMPLE_RATE))
      this._callbacks.onLocalAudioLevel?.(levelOf(new Int16Array(ev.data), 0x8000))
    }
    if (!this.stream) throw new Error("Mikrofon akışı açılamadı")
    ctx.createMediaStreamSource(this.stream).connect(node)
    this.micCtx = ctx
    this.node = node
  }

  private receive(data: unknown) {
    if (!(data instanceof ArrayBuffer)) return
    const frame = decodeFrame(data)
    if (frame.kind === "audio") {
      try {
        this.player.enqueue(frame.pcm, frame.sampleRate)
      } catch (err) {
        console.error("voice.playback_error", err) // sessiz kalmasın: çalınamayan parça konsolda görünür
      }
    } else if (frame.kind === "interruption") this.player.flush()
    else if (frame.kind === "message") {
      // eslint-disable-next-line @typescript-eslint/no-unsafe-type-assertion -- izin (ADR-094 ek 10): pipecat RTVI iletisi, etiket aşağıda denetlenir
      const msg = frame.message as RTVIMessage
      if (msg && msg.label === "rtvi-ai") this._onMessage(msg)
    }
  }

  private send(bytes: Uint8Array) {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(new Uint8Array(bytes))
  }

  private async closed(code: number) {
    this.ws = null
    await this.release()
    if (code !== 1000) this._callbacks.onError?.(RTVIMessage.error(`closed:${code}`, true))
    this.state = "disconnected"
    this._callbacks.onDisconnected?.()
  }

  private async release() {
    if (this.levelTimer) clearInterval(this.levelTimer)
    this.levelTimer = null
    this.node?.disconnect()
    this.node = null
    await this.micCtx?.close()
    this.micCtx = null
    this.stream?.getTracks().forEach((t) => t.stop())
    this.stream = null
    await this.player.stop()
  }
}
