/** Ses dinleme oynatıcısı (GSS Kabul 5): aynı anda tek ses — yeni dinleme öncekini durdurur, aynı sese ikinci basış
 * durdurur. Ses Blob olarak gelir; nesne adresi oynatma bitince, durdurunca ve bileşen sökülünce bırakılır. Hata
 * Türkçe bildirimle (`errorMessage`, hız sınırında saatlik dinleme sınırı). */
import { useCallback, useEffect, useRef, useState } from "react"
import { toast } from "sonner"

import { blobUrl } from "@/lib/download"
import { errorMessage } from "@/lib/errors"
import { listenVoice } from "./api"

export type VoicePreviewState = { id: string; phase: "loading" | "playing" } | null

type Playback = { id: string; abort: AbortController; audio?: HTMLAudioElement; url?: string }

export function useVoicePreview() {
  const [state, setState] = useState<VoicePreviewState>(null)
  const current = useRef<Playback | null>(null)

  const stop = useCallback(() => {
    const playback = current.current
    current.current = null
    if (playback) {
      playback.abort.abort()
      playback.audio?.pause()
      if (playback.url) URL.revokeObjectURL(playback.url)
    }
    setState(null)
  }, [])

  useEffect(() => stop, [stop])

  const toggle = useCallback(
    async (id: string) => {
      const same = current.current?.id === id
      stop()
      if (same) return
      const playback: Playback = { id, abort: new AbortController() }
      current.current = playback
      setState({ id, phase: "loading" })
      try {
        const blob = await listenVoice(id, playback.abort.signal)
        if (current.current !== playback) return
        playback.url = blobUrl(blob)
        playback.audio = new Audio(playback.url)
        playback.audio.onended = () => current.current === playback && stop()
        await playback.audio.play()
        if (current.current === playback) setState({ id, phase: "playing" })
      } catch (error) {
        if (current.current !== playback) return
        stop()
        toast.error(errorMessage(error, "voice_preview"))
      }
    },
    [stop]
  )

  return { state, toggle }
}
