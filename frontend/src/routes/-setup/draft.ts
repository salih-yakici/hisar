/** İlk kurulum formu (IKK): öneri cümleleri, şema ve sekmedeki taslak. */
import { z } from "zod"

import { limitError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"
import { draftOver } from "@/lib/session-state"

export const NAME_MAX = 40
export const IDENTITY_MAX = 1000
export const STYLE_MAX = 2000

/** Backend `GeneralAssistantSetupIn` ile hizalı: ad 1–40; kimlik ve üslup birlikte `instructions` olur. */
export const setupSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, k("Devam etmek için bir ad yaz."))
    .max(NAME_MAX, limitError(k("En fazla {{max}} karakter."), NAME_MAX)),
  identity: z
    .string()
    .trim()
    .min(1, k("Asistanın kim olduğunu bir cümleyle yaz."))
    .max(IDENTITY_MAX, limitError(k("En fazla {{max}} karakter."), IDENTITY_MAX)),
  style: z
    .string()
    .trim()
    .max(STYLE_MAX, limitError(k("En fazla {{max}} karakter."), STYLE_MAX)),
  avatar: z.string().nullable(),
})
export type SetupValues = z.output<typeof setupSchema>

// Öneri cümleleri kurumun talimatına yazılır: onaylı Türkçe metin, arayüz dilinden bağımsız; çevrilmez (TL 2026-12-29)
const STYLE_TAIL = "Kullanıcının dilinde cevap ver. Bilmediğin bilgiyi uydurma; emin olmadığın yerde bunu söyle."
export const TONES = [
  {
    id: "formal",
    label: k("Resmî"),
    hint: k("Yazışma dili, tam cümle"),
    text: `Resmî bir dil kullan, tam cümlelerle yaz. ${STYLE_TAIL}`,
  },
  {
    id: "concise",
    label: k("Kısa ve net"),
    hint: k("Önce sonuç, az söz"),
    text: `Kısa ve net cevap ver, önce sonucu söyle. ${STYLE_TAIL}`,
  },
  {
    id: "friendly",
    label: k("Samimi"),
    hint: k("Sıcak, sade dil"),
    text: `Samimi ve sade bir dil kullan. ${STYLE_TAIL}`,
  },
] as const

/** Kutudaki metin hazır üsluplardan biriyse o; elle değiştirilmişse ya da kurumun bugünkü metniyse yok. */
export const toneOf = (style: string) => TONES.find((tone) => tone.text === style.trim())

export function suggestIdentity(org: string, name: string): string {
  const named = name.trim() ? `, adın ${name.trim()}` : ""
  return `Sen ${org} kurumunun asistanısın${named}. Çalışanlara günlük işlerinde yardım edersin.`
}

/** Talimata giden metin: ekrandaki kimlik ve altında üslup kutusu, eksiksiz ve eksiz. */
export const instructionsOf = ({ identity, style }: SetupValues): string =>
  [identity, style].filter((part) => part !== "").join("\n")

/** Belgeler'den sonraki adım: son bakış. */
export const REVIEW = 4

/** Sekmede tutulan taslak: yazılanlar, bulunulan adım ve tamamlananlar. Dosya adı ya da içeriği tutulmaz (K10). */
export interface SetupDraft extends SetupValues {
  step: number
  done: number[]
}

export function parseDraft(base: SetupDraft, raw: unknown): SetupDraft {
  const draft = draftOver(base, raw)
  const known = Number.isInteger(draft.step) && draft.step >= 0 && draft.step <= REVIEW
  return { ...draft, step: known && draft.name.trim() ? draft.step : 0 }
}
