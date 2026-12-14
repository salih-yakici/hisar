import { enumMap } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { modelKindValues } from "@/lib/ops-api-types.gen"

/** Model türü etiketi (Fiyatlar ve Modeller panelleri). */
export const KIND = enumMap(modelKindValues)<string>({
  chat: k("Sohbet"),
  embedding: k("Gömme"),
  rerank: k("Yeniden sıralama"),
  transcription: k("Konuşmadan yazıya"),
  speech: k("Yazıdan sese"),
})
