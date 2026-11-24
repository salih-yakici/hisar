/** Kurum ayarı formlarının şemaları ve ortak sınırları (sunucu şemasıyla aynı ürün sabitleri). */
import { z } from "zod"
import { ssoConfigOutProtocolValues, ssoConfigOutProviderValues } from "@/lib/api-types.gen"
import { k } from "@/lib/i18n"
import { limitError } from "@/lib/form-errors"

/** Kurum geneli asistan talimatı ve genel asistan talimatının üst sınırı (karakter). */
export const INSTRUCTIONS_MAX = 4000

/** Bağlantı alanı sınırları (backend SSO şemasıyla aynı). */
const URL_MAX = 300
const FIELD_MAX = 200
const SECRET_MAX = 500

/** Kurum SSO sihirbazı (ADR-034) — backend SsoIn / domain.sso.clean_draft ile hizalı. */
export const ssoSchema = z
  .object({
    protocol: z.enum(ssoConfigOutProtocolValues),
    provider: z.enum(ssoConfigOutProviderValues),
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
