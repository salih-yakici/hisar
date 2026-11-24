import { z } from "zod"

import {
  apiConnectInAuthValues,
  identityModeValues,
  mcpConnectInAuthValues,
  mcpCredentialsInAuthAnyOf0Values,
} from "@/lib/api-types.gen"
import { nonNullValues } from "@/lib/enum-map"
import { limitError } from "@/lib/form-errors"
import { k } from "@/lib/i18n"
import type { McpCard, McpConnectInput, RuleChannel } from "./types"
import { NO_VALUE, badNumber } from "@/features/mcp/tool-rule-labels"
import type { Effect, Op } from "@/features/mcp/tool-rule-labels"

/** MCP bağlantısı sınırları (backend McpConnectIn ile aynı). */
const MCP_NAME_MIN = 3
const MCP_NAME_MAX = 60
const MCP_URL_MAX = 300
const MCP_USER_MAX = 200
const CONTEXT_MAX = 1000

/** REST API bağlantısı sınırları (backend ApiConnectIn ile aynı). */
const API_NAME_MAX = 60
const API_BASE_URL_MAX = 300
const API_SPEC_URL_MAX = 500
const API_AUTH_NAME_MAX = 64
const API_SECRET_MAX = 4000

/** Kurum kuralı sınırları (backend ToolRuleIn ile aynı). */
const RULE_NAME_MAX = 80
const RULE_MESSAGE_MAX = 300
const CONDITION_FIELD_MAX = 120
const CONDITION_VALUE_MAX = 200
const CONDITION_LIST_MAX = 2000

const maxText = (max: number) => limitError(k("En fazla {{max}} karakter."), max)

/** Basic kimlikte kullanıcı adı: iki nokta ve boşluk içermez (sır `kullanici:anahtar` olarak gider). */
const BASIC_USER = /^[^:\s]+$/

export type McpAuth = McpConnectInput["auth"]

/** Gönderilen sır: kimlik yoksa `null`, basic'te `kullanici:anahtar`. */
export const secretOf = (auth: McpAuth, user: string, secret: string) =>
  auth === "none" ? null : auth === "basic" ? `${user.trim()}:${secret.trim()}` : secret.trim()

/** Kimlik doğrulama varsa sır dolu; basic'te kullanıcı adı geçerli. */
function checkSecret(v: { auth: McpAuth; user: string; secret: string }, ctx: z.RefinementCtx) {
  if (v.auth !== "none" && !v.secret.trim())
    ctx.addIssue({ code: "custom", path: ["secret"], message: k("Anahtarı ya da belirteci gir.") })
  if (v.auth === "basic" && !BASIC_USER.test(v.user.trim()))
    ctx.addIssue({ code: "custom", path: ["user"], message: k("Kullanıcı adını gir (iki nokta ve boşluk olmadan).") })
}

const oauthClient = z.object({
  client_id: z.string(),
  client_secret: z.string(),
  authorization_endpoint: z.string(),
  token_endpoint: z.string(),
  scopes: z.string(),
})

/** MCP bağla: katalog kartının adresi, bağlam zorunluluğu ve veri çıkışı onayı karta göre (ADR-072, K4). */
export const mcpConnectSchemaFor = (card: McpCard | null) =>
  z
    .object({
      name: z
        .string()
        .trim()
        .min(MCP_NAME_MIN, limitError(k("En az {{min}} karakter."), MCP_NAME_MIN))
        .max(MCP_NAME_MAX, maxText(MCP_NAME_MAX)),
      url: z.string().trim().max(MCP_URL_MAX, maxText(MCP_URL_MAX)),
      mode: z.enum(identityModeValues),
      auth: z.enum(mcpConnectInAuthValues),
      user: z.string().max(MCP_USER_MAX, maxText(MCP_USER_MAX)),
      secret: z.string(),
      context: z.string().trim().max(CONTEXT_MAX, maxText(CONTEXT_MAX)),
      accepted: z.boolean(),
      client: oauthClient,
    })
    .superRefine((v, ctx) => {
      if (!card?.url && !v.url) ctx.addIssue({ code: "custom", path: ["url"], message: k("MCP adresini gir.") })
      if (v.mode !== "user") checkSecret(v, ctx)
      if (card?.context_required && !v.context)
        ctx.addIssue({ code: "custom", path: ["context"], message: k("Bu bilgi gerekli.") })
      if (card?.data_leaves && !v.accepted)
        ctx.addIssue({ code: "custom", path: ["accepted"], message: k("Devam etmek için onay ver.") })
    })

export type McpConnectForm = z.input<ReturnType<typeof mcpConnectSchemaFor>>

/** MCP kimlik bilgisini yenile: katalog kartında kimlik türü karttan gelir (`fixed`). */
export const mcpCredentialsSchemaFor = (fixed: McpAuth | null) =>
  z
    .object({
      // Uç McpCredentialsIn alır; null (katalog kartında tür karttan gelir) formda seçenek değil (K9)
      auth: z.enum(nonNullValues(mcpCredentialsInAuthAnyOf0Values)),
      user: z.string().max(MCP_USER_MAX, maxText(MCP_USER_MAX)),
      secret: z.string(),
    })
    .superRefine((v, ctx) => checkSecret({ ...v, auth: fixed ?? v.auth }, ctx))

export type McpCredentialsForm = z.input<ReturnType<typeof mcpCredentialsSchemaFor>>

/** REST kimlik alanları (bağlarken ve yenilerken ortak; API alan adlarıyla). */
const apiAuthFields = {
  auth: z.enum(apiConnectInAuthValues),
  auth_name: z.string().trim().max(API_AUTH_NAME_MAX, maxText(API_AUTH_NAME_MAX)),
  secret: z.string().max(API_SECRET_MAX, maxText(API_SECRET_MAX)),
}

export const apiCredentialsSchema = z.object(apiAuthFields)
export type ApiCredentialsFormValues = z.input<typeof apiCredentialsSchema>

/** REST API bağla (ADR-051): önizlemeden sonra ad, temel adres ve en az bir işlem. */
export const apiConnectSchema = z.object({
  name: z.string().trim().min(1, k("Bağlantıya bir ad ver.")).max(API_NAME_MAX, maxText(API_NAME_MAX)),
  base_url: z.string().trim().min(1, k("Temel adresi gir.")).max(API_BASE_URL_MAX, maxText(API_BASE_URL_MAX)),
  ...apiAuthFields,
  source: z.enum(["url", "file", "text", "manual"]),
  spec_url: z.string().trim().max(API_SPEC_URL_MAX, maxText(API_SPEC_URL_MAX)),
  spec_text: z.string(),
  context: z.string().trim().max(CONTEXT_MAX, maxText(CONTEXT_MAX)),
  selected: z.array(z.string()).min(1, k("En az bir işlem seç.")),
})

export type ApiConnectFormValues = z.input<typeof apiConnectSchema>

/** "Dene": girdi bir JSON nesnesi. */
export const apiTrySchema = z.object({
  name: z.string(),
  args: z.string().refine((v) => jsonObject(v) !== null, k("Geçerli bir JSON nesnesi yaz.")),
})

export type ApiTryFormValues = z.input<typeof apiTrySchema>

export function jsonObject(text: string): Record<string, unknown> | null {
  try {
    const v: unknown = JSON.parse(text || "{}")
    return v && typeof v === "object" && !Array.isArray(v) ? (v as Record<string, unknown>) : null
  } catch {
    return null
  }
}

const listOp = (op: Op) => op === "in" || op === "not_in"

const condition = z
  .object({
    field: z.string().trim().min(1, k("Alanı yaz.")).max(CONDITION_FIELD_MAX, maxText(CONDITION_FIELD_MAX)),
    op: z.custom<Op>((v) => typeof v === "string"),
    value: z.string(),
  })
  .superRefine((c, ctx) => {
    if (NO_VALUE.includes(c.op)) return
    const max = listOp(c.op) ? CONDITION_LIST_MAX : CONDITION_VALUE_MAX
    if (!c.value.trim()) ctx.addIssue({ code: "custom", path: ["value"], message: k("Değeri yaz.") })
    else if (badNumber(c)) ctx.addIssue({ code: "custom", path: ["value"], message: k("Sayı gir.") })
    else if (c.value.length > max) ctx.addIssue({ code: "custom", path: ["value"], message: maxText(max).error() })
  })

/** Kurum kuralı (ADR-049): onay isteyen etkiler onaylı yazma aracında, "kendisi yapsın" tek onaylı yazma aracında. */
export const toolRuleSchemaFor = ({ writable, autoable }: { writable: boolean; autoable: boolean }) =>
  z
    .object({
      name: z.string().trim().min(1, k("Kurala bir ad ver.")).max(RULE_NAME_MAX, maxText(RULE_NAME_MAX)),
      connection: z.string().min(1),
      tool: z.string(),
      conditions: z.array(condition),
      effect: z.custom<Effect>((v) => typeof v === "string"),
      message: z.string().trim().max(RULE_MESSAGE_MAX, maxText(RULE_MESSAGE_MAX)),
      assistants: z.array(z.string()),
      channels: z.array(z.custom<RuleChannel>((v) => typeof v === "string")),
      approvers: z.array(z.string()),
    })
    .superRefine((v, ctx) => {
      if (((v.effect === "approve" || v.effect === "second") && !writable) || (v.effect === "auto" && !autoable))
        ctx.addIssue({ code: "custom", path: ["effect"], message: k("Bu sonuç seçilen araçta kullanılamaz.") })
    })

export type ToolRuleFormValues = z.input<ReturnType<typeof toolRuleSchemaFor>>
