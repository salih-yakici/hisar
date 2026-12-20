/** Konuşma tanıma kancaları: Ses stüdyosu ve sohbetteki yazdırma (GSA) aynı kurulum durumunu ve ucu kullanır. */
import { useMutation, useQuery } from "@tanstack/react-query"

import { availabilityQueryOptions, transcribe } from "./api"

/** Ses hizmetlerinin kurulum durumu (`stt`, `tts`); `enabled` kapalıysa sorulmaz (ör. ses izni yok). */
export const useVoiceAvailability = (enabled = true) => useQuery({ ...availabilityQueryOptions, enabled })

export const useTranscribe = () => useMutation({ mutationFn: transcribe })
