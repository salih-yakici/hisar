import { useCallback, useEffect, useRef, useState } from "react"
import { SECOND_MS } from "@/lib/query-timing"

export type RecorderState = "idle" | "recording" | "denied" | "unsupported"

/** Mikrofon kaydı (tarayıcının MediaRecorder'ı, yeni bağımlılık yok). Kayıt bitince Blob; süre saniye olarak akar.
 * Kayıt sürerken bileşen kaldırılırsa kayıt atılır: `onDone` çağrılmaz (ses yazıya dökülmeye gitmez). */
export function useRecorder(maxSeconds = 300) {
  const [state, setState] = useState<RecorderState>(() =>
    typeof window !== "undefined" && "MediaRecorder" in window && navigator.mediaDevices ? "idle" : "unsupported"
  )
  const [seconds, setSeconds] = useState(0)
  const recorder = useRef<MediaRecorder | null>(null)
  const timer = useRef<ReturnType<typeof setInterval> | null>(null)
  const alive = useRef(true)

  const release = useCallback(() => {
    if (timer.current) clearInterval(timer.current)
    timer.current = null
    recorder.current?.stream.getTracks().forEach((track) => track.stop())
    recorder.current = null
  }, [])

  useEffect(() => {
    alive.current = true
    return () => {
      alive.current = false
      release()
    }
  }, [release])

  const start = useCallback(
    async (onDone: (blob: Blob) => void) => {
      let stream: MediaStream
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      } catch {
        setState("denied")
        return
      }
      const chunks: Blob[] = []
      const rec = new MediaRecorder(stream)
      rec.ondataavailable = (e) => e.data.size && chunks.push(e.data)
      rec.onstop = () => {
        release()
        if (!alive.current) return // bileşen kaldırıldı: kayıt atılır
        setState("idle")
        onDone(new Blob(chunks, { type: rec.mimeType }))
      }
      recorder.current = rec
      setSeconds(0)
      setState("recording")
      rec.start()
      timer.current = setInterval(() => {
        setSeconds((s) => {
          if (s + 1 >= maxSeconds) recorder.current?.stop()
          return s + 1
        })
      }, SECOND_MS)
    },
    [maxSeconds, release]
  )

  const stop = useCallback(() => recorder.current?.stop(), [])

  return { state, seconds, start, stop }
}
