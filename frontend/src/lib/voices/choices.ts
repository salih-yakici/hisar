/** Görüşme için seçilebilir sesler (GSS): örneksiz "Varsayılan" listede yok, görüşme sesi (Duru) her zaman var.
 * Genel sohbetin ses seçicisi ve sihirbazın ses kanalı aynı kuralı okur. */
import { CALL_VOICE, DEFAULT_VOICE } from "@/lib/voice"
import type { Voice } from "./api"

/** Liste Duru'yu taşımıyorsa (ses kayıt defteri kapalı kurulum) eklenen satır; görüşme yine Duru ile yapılır. */
const CALL_VOICE_ROW: Voice = {
  id: CALL_VOICE,
  name: "Duru",
  description: "",
  kind: "preset",
  language: "tr",
  tags: [],
}

/** `/voice/voices` listesinden görüşme seçenekleri: "default" çıkar, Duru yoksa başa eklenir. */
export function callVoiceChoices(list: readonly Voice[]): Voice[] {
  const voices = list.filter((v) => v.id !== DEFAULT_VOICE)
  return voices.some((v) => v.id === CALL_VOICE) ? voices : [CALL_VOICE_ROW, ...voices]
}

/** Liste görüşmeye uygun ses taşıyor mu (yalnızca örneksiz ses geliyorsa ses modelleri bu kurulumda kapalıdır). */
export const hasCallVoices = (list: readonly Voice[]) => list.some((v) => v.id !== DEFAULT_VOICE)

/** Kayıtlı ses görüşmede: örneksiz "default" → Duru (sunucudaki bilet kuralının formdaki karşılığı). */
export const callVoiceOf = (voice: string) => (voice === DEFAULT_VOICE ? CALL_VOICE : voice)
