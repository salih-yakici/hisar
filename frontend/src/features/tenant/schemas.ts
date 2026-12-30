/** Kurum ayarı formlarının şemaları ve ortak sınırları (sunucu şemasıyla aynı ürün sabitleri). */
import { z } from "zod"
import { ssoInProtocolValues, ssoInProviderValues } from "@/lib/api-types.gen"
import { k } from "@/lib/i18n"
import { limitError, rangeError } from "@/lib/form-errors"
import { reasoningField } from "@/lib/models/reasoning"
import type { GeneralAssistant, GeneralAssistantInput } from "./types"

/** Kurum geneli asistan talimatı ve genel asistan talimatının üst sınırı (karakter). */
export const INSTRUCTIONS_MAX = 4000

/** Genel sohbete bağlanabilecek en çok koleksiyon (backend `MAX_COLLECTIONS`, OpenAPI max_length). */
const COLLECTIONS_MAX = 20

/** Ses kimliğinin üst sınırı (backend `GeneralAssistantIn.voice`, OpenAPI max_length). */
const VOICE_ID_MAX = 40

/** Genel sohbet yetenek anahtarları (GY): adlar backend `GeneralSwitch`, varsayılanlar `GeneralAssistantSettings`
 * ile aynı. Yanıtta alan yoksa (`null`) varsayılan geçerlidir. */
export const GENERAL_CAPABILITY_DEFAULTS = {
  code_exec: true,
  file_upload: true,
  documents: true,
  user_memory: true,
  web_search: false,
  plan_mode_allowed: true,
  charts: true,
  presentations: true,
  voice_call: false,
} as const satisfies Record<string, boolean>

export type GeneralCapability = keyof typeof GENERAL_CAPABILITY_DEFAULTS
export type GeneralCapabilities = Record<GeneralCapability, boolean>

/** Ayarın anahtarları, varsayılanla doldurulmuş (Sohbet ekranı, Belleğim ve ayar paneli aynı kuralı okur). */
export function generalCapabilities(data: GeneralAssistant): GeneralCapabilities {
  return {
    code_exec: data.code_exec ?? GENERAL_CAPABILITY_DEFAULTS.code_exec,
    file_upload: data.file_upload ?? GENERAL_CAPABILITY_DEFAULTS.file_upload,
    documents: data.documents ?? GENERAL_CAPABILITY_DEFAULTS.documents,
    user_memory: data.user_memory ?? GENERAL_CAPABILITY_DEFAULTS.user_memory,
    web_search: data.web_search ?? GENERAL_CAPABILITY_DEFAULTS.web_search,
    plan_mode_allowed: data.plan_mode_allowed ?? GENERAL_CAPABILITY_DEFAULTS.plan_mode_allowed,
    charts: data.charts ?? GENERAL_CAPABILITY_DEFAULTS.charts,
    presentations: data.presentations ?? GENERAL_CAPABILITY_DEFAULTS.presentations,
    voice_call: data.voice_call ?? GENERAL_CAPABILITY_DEFAULTS.voice_call,
  }
}

export const GENERAL_NAME_MAX = 40

/** Genel asistan ayarı formu (ADR-037, GY) — backend GeneralAssistantIn ve GeneralAssistantCollectionsIn ile hizalı. */
export const generalAssistantSchema = z.object({
  enabled: z.boolean(),
  // Kurumun verdiği ad (IKK): boş = "Genel asistan"
  name: z
    .string()
    .trim()
    .max(GENERAL_NAME_MAX, limitError(k("En fazla {{max}} karakter."), GENERAL_NAME_MAX)),
  avatar: z.string().nullable(), // hazır simge (`preset:…`); null = yerleşik simge
  instructions: z
    .string()
    .trim()
    .max(INSTRUCTIONS_MAX, limitError(k("En fazla {{max}} karakter."), INSTRUCTIONS_MAX)),
  code_exec: z.boolean(),
  file_upload: z.boolean(),
  documents: z.boolean(),
  user_memory: z.boolean(),
  web_search: z.boolean(),
  plan_mode_allowed: z.boolean(),
  charts: z.boolean(),
  presentations: z.boolean(),
  voice_call: z.boolean(),
  reasoning_effort: reasoningField, // genel sohbette düşünme (RE); "" = model varsayılanı, Kapalı başlar (K1)
  // Görüşme sesi (GSS): null = seçilmedi, görüşme Duru ile; uygunluk sunucuda (422 alanın altına)
  voice: z.string().min(1).max(VOICE_ID_MAX).nullable(),
  collection_ids: z
    .array(z.string())
    .max(COLLECTIONS_MAX, limitError(k("En fazla {{max}} koleksiyon."), COLLECTIONS_MAX)),
})

export type GeneralAssistantFormValues = z.output<typeof generalAssistantSchema>

/** PUT gövdesi. `sendReasoning`: düşünme seçimi ekranda mı (modelin yeteneği var); değilse anahtar gitmez, kayıtlı
 * değer değişmez. Gidince boş seçim `null` (boşaltır, sunucu varsayılanı; RE). `saved`: kayıtlı ayar; ad, simge ve
 * görüşme sesi yalnızca kullanıcı değiştirdiyse gider (GSS: kayıtlı ses sonradan uygunsuz olsa da öteki alanlar
 * kaydedilir). Boş ad `null` gider (IKK). */
export function toGeneralAssistantBody(
  v: GeneralAssistantFormValues,
  sendReasoning: boolean,
  saved: Pick<GeneralAssistant, "name" | "avatar" | "voice">
): GeneralAssistantInput {
  return {
    enabled: v.enabled,
    ...((v.name || null) !== (saved.name ?? null) && { name: v.name || null }),
    ...(v.avatar !== (saved.avatar ?? null) && { avatar: v.avatar }),
    instructions: v.instructions,
    code_exec: v.code_exec,
    file_upload: v.file_upload,
    documents: v.documents,
    user_memory: v.user_memory,
    web_search: v.web_search,
    plan_mode_allowed: v.plan_mode_allowed,
    charts: v.charts,
    presentations: v.presentations,
    voice_call: v.voice_call,
    ...(sendReasoning && { reasoning_effort: v.reasoning_effort || null }),
    // Değişmediyse anahtar gitmez, kayıtlı değer aynen kalır; ekrandan boşaltma yok (Duru seçimi "duru" yazar)
    ...(v.voice !== null && v.voice !== (saved.voice ?? null) && { voice: v.voice }),
  }
}

/** Bağlantı alanı sınırları (backend SSO şemasıyla aynı). */
const URL_MAX = 300
const FIELD_MAX = 200
const SECRET_MAX = 500

/** Kurum SSO sihirbazı (ADR-034) — backend SsoIn / domain.sso.clean_draft ile hizalı. */
export const ssoSchema = z
  .object({
    protocol: z.enum(ssoInProtocolValues),
    provider: z.enum(ssoInProviderValues),
    metadata_url: z
      .string()
      .trim()
      .min(1, k("Meta veri adresini gir."))
      .max(URL_MAX, limitError(k("En fazla {{max}} karakter."), URL_MAX))
      // https ve genel adres kuralı sunucuda (yerel geliştirmede deneme realm'i http olabilir)
      .refine((v) => /^https?:\/\/[^\s/]+\/\S*$/.test(v), k("https:// ile başlayan tam adres gir.")),
    client_id: z
      .string()
      .trim()
      .max(FIELD_MAX, limitError(k("En fazla {{max}} karakter."), FIELD_MAX)),
    client_secret: z.string().max(SECRET_MAX, limitError(k("En fazla {{max}} karakter."), SECRET_MAX)),
    has_secret: z.boolean(),
    domain: z
      .string()
      .trim()
      .toLowerCase()
      .min(1, k("Kurumunun e-posta alan adını gir."))
      .refine(
        (v) => /^@?([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}\.?$/.test(v),
        k("firma.com.tr biçiminde gir.")
      ),
    email_claim: z
      .string()
      .trim()
      .max(FIELD_MAX, limitError(k("En fazla {{max}} karakter."), FIELD_MAX)),
    group_claim: z
      .string()
      .trim()
      .max(FIELD_MAX, limitError(k("En fazla {{max}} karakter."), FIELD_MAX)),
  })
  .superRefine((v, ctx) => {
    if (v.protocol !== "oidc") return
    if (!v.client_id) ctx.addIssue({ code: "custom", path: ["client_id"], message: k("İstemci kimliğini gir.") })
    if (!v.client_secret.trim() && !v.has_secret)
      ctx.addIssue({ code: "custom", path: ["client_secret"], message: k("İstemci sırrını gir.") })
  })

export type SsoFormInput = z.input<typeof ssoSchema>
export type SsoFormValues = z.output<typeof ssoSchema>

export function toSsoBody(v: SsoFormValues) {
  return {
    protocol: v.protocol,
    provider: v.provider,
    metadata_url: v.metadata_url,
    client_id: v.protocol === "oidc" ? v.client_id : null,
    client_secret: v.protocol === "oidc" && v.client_secret.trim() ? v.client_secret.trim() : null,
    domain: v.domain.replace(/^@/, "").replace(/\.$/, ""),
    email_claim: v.email_claim || null,
    group_claim: v.group_claim || null,
  }
}

/** Sağlayıcının meta veri adresi nerede (yer tutucu örnek). */
export const METADATA_HINTS: Record<string, string> = {
  "oidc/entra": "https://login.microsoftonline.com/<dizin-kimliği>/v2.0/.well-known/openid-configuration",
  "saml/entra":
    "https://login.microsoftonline.com/<dizin-kimliği>/federationmetadata/2007-06/federationmetadata.xml?appid=<uygulama-kimliği>",
  "oidc/adfs": "https://adfs.firma.com.tr/adfs/.well-known/openid-configuration",
  "saml/adfs": "https://adfs.firma.com.tr/FederationMetadata/2007-06/FederationMetadata.xml",
  "oidc/google": "https://accounts.google.com/.well-known/openid-configuration",
  "saml/google": "https://<Google Yönetici Konsolu'ndan indirilen meta veri adresi>",
  "oidc/okta": "https://<kurum>.okta.com/.well-known/openid-configuration",
  "saml/okta": "https://<kurum>.okta.com/app/<uygulama>/sso/saml/metadata",
  "oidc/other": "https://<sağlayıcı>/.well-known/openid-configuration",
  "saml/other": "https://<sağlayıcı>/saml/metadata",
}

/** Koşu ayrıntısı kaydı (KAY): süre aralığı sunucudan. */
export function runDetailSchemaFor(min: number, max: number) {
  const range = rangeError(k("{{min}} ile {{max}} arasında bir sayı yaz."), min, max)
  return z.object({ allowed: z.boolean(), retention_days: z.number(range).int(range).min(min, range).max(max, range) })
}
