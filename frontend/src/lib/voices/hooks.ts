import { useQuery } from "@tanstack/react-query"

import { voiceLibraryQueryOptions, voicesListQueryOptions } from "./api"

/** Kurumun sesleri (`voice.use`); genel sohbetin ses seçicisi okur (GSS). */
export const useVoiceList = () => useQuery(voicesListQueryOptions)

/** Kurumun ses kütüphanesi (`voice.use`): genel sohbet seçicisinin kurum sesleri onaylı ve kısıtsız olanlardan (GSS). */
export const useVoiceLibrary = () => useQuery(voiceLibraryQueryOptions)
