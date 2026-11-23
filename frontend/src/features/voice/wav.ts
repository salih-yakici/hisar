/**
 * Tarayıcı kaydını (MediaRecorder: webm / ogg Opus) yazıya dökmeden önce 16 kHz tek kanal 16 bit WAV'a çevirir.
 * Neden: Whisper'ın sunucusu (vLLM) webm çözmek için imajdaki FFmpeg'e bağlı; WAV her durumda çözülür ve 16 kHz
 * Whisper'ın kendi örnekleme hızı (yükleme de küçülür). Yalnızca tarayıcının kendi Web Audio API'si.
 */
import { SPEECH_SAMPLE_RATE } from "@/lib/voice"

/** Kaydın kalitesi (örnek kayıt için): süre, tepe ve ortalama seviye. */
export interface RecordingQuality {
  seconds: number
  peak: number
  rms: number
}

/** Seviye değerlendirmesi: sessiz (mikrofon uzak / kapalı), kırpılmış (çok yakın / yüksek) ya da iyi. */
export function judgeLevel(q: Pick<RecordingQuality, "peak" | "rms">): "quiet" | "clipped" | "good" {
  if (q.peak >= 0.99) return "clipped"
  if (q.rms < 0.01) return "quiet"
  return "good"
}

export function measure(samples: Float32Array, sampleRate: number): RecordingQuality {
  let peak = 0
  let sum = 0
  for (const v of samples) {
    const a = Math.abs(v)
    if (a > peak) peak = a
    sum += v * v
  }
  return { seconds: samples.length / sampleRate, peak, rms: samples.length ? Math.sqrt(sum / samples.length) : 0 }
}

/** Kayıt → WAV dosyası ve kalitesi. */
export async function recordingToWavWithQuality(
  blob: Blob,
  name = "kayit.wav"
): Promise<{ file: File; quality: RecordingQuality }> {
  const samples = await resample(blob)
  return {
    file: new File([encodeWav(samples, SPEECH_SAMPLE_RATE)], name, { type: "audio/wav" }),
    quality: measure(samples, SPEECH_SAMPLE_RATE),
  }
}

/** Kayıt → WAV dosyası (decodeAudioData + OfflineAudioContext ile yeniden örnekleme). */
export async function recordingToWav(blob: Blob, name = "kayit.wav"): Promise<File> {
  return new File([encodeWav(await resample(blob), SPEECH_SAMPLE_RATE)], name, { type: "audio/wav" })
}

async function resample(blob: Blob): Promise<Float32Array> {
  const decoder = new AudioContext()
  try {
    const decoded = await decoder.decodeAudioData(await blob.arrayBuffer())
    const length = Math.max(1, Math.ceil(decoded.duration * SPEECH_SAMPLE_RATE))
    const offline = new OfflineAudioContext(1, length, SPEECH_SAMPLE_RATE)
    const source = offline.createBufferSource()
    source.buffer = decoded
    source.connect(offline.destination)
    source.start()
    const rendered = await offline.startRendering()
    return rendered.getChannelData(0)
  } finally {
    void decoder.close()
  }
}

/** PCM örnekleri (-1…1) → 16 bit tek kanal WAV baytları. */
export function encodeWav(samples: Float32Array, sampleRate: number): ArrayBuffer {
  const buffer = new ArrayBuffer(44 + samples.length * 2)
  const view = new DataView(buffer)
  const text = (offset: number, value: string) => {
    for (let i = 0; i < value.length; i++) view.setUint8(offset + i, value.charCodeAt(i))
  }
  text(0, "RIFF")
  view.setUint32(4, 36 + samples.length * 2, true)
  text(8, "WAVE")
  text(12, "fmt ")
  view.setUint32(16, 16, true) // fmt bölümü boyu
  view.setUint16(20, 1, true) // PCM
  view.setUint16(22, 1, true) // tek kanal
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * 2, true) // bayt / sn
  view.setUint16(32, 2, true) // blok hizası
  view.setUint16(34, 16, true) // bit
  text(36, "data")
  view.setUint32(40, samples.length * 2, true)
  samples.forEach((s, i) => {
    const clamped = Math.max(-1, Math.min(1, s))
    view.setInt16(44 + i * 2, clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff, true)
  })
  return buffer
}
