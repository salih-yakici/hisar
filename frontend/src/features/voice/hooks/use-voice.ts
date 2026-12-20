import { useMutation, useQuery } from "@tanstack/react-query"
import { useEffect, useState } from "react"

import { detectWatermark, readingQueryOptions, synthesize } from "../api"
import { availabilityQueryOptions, transcribe } from "@/lib/speech/api"
import { voicesListQueryOptions } from "@/lib/voices/api"

/** Yazma durunca istek atılır (her tuşta değil). */
const SETTLE_MS = 400

export const useVoiceAvailability = () => useQuery(availabilityQueryOptions)

export const useVoices = (enabled: boolean) => useQuery({ ...voicesListQueryOptions, enabled })

/** Yazdıkça okunuş: 400 ms durunca istenir, önceki sonuç yenisi gelene kadar ekranda kalır (titreme yok). */
export function useReading(text: string, enabled: boolean) {
  const [settled, setSettled] = useState(text)
  useEffect(() => {
    const timer = setTimeout(() => setSettled(text), SETTLE_MS)
    return () => clearTimeout(timer)
  }, [text])
  const trimmed = settled.trim()
  return useQuery({
    ...readingQueryOptions(settled),
    enabled: enabled && trimmed.length > 0,
    placeholderData: (previous) => previous,
  })
}

export const useSynthesize = () => useMutation({ mutationFn: synthesize })

export const useTranscribe = () => useMutation({ mutationFn: transcribe })

export const useDetectWatermark = () => useMutation({ mutationFn: detectWatermark })
