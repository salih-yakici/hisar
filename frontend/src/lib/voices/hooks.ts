import { useQuery } from "@tanstack/react-query"

import { voicesListQueryOptions } from "./api"

/** Kurumun sesleri (`voice.use`); genel sohbetin ses seçicisi okur (GSS). */
export const useVoiceList = () => useQuery(voicesListQueryOptions)
