/**
 * REST ucunun formu (ARC): kayıtlı uç → form değerleri → istek; saf.
 *
 * - Gönderilen gövde şeması ile ekrandaki satırlar aynı şemadan okunur (`bodySchema`).
 * - Formun gösteremediği parametre şeması (`type: null`) ve değiştirilmemiş gövde aynen geri gider.
 * - `changesMeaning` sunucunun "bir ad, bir anlam" kuralını (`domain/api_operations.same_meaning`) kaydetmeden önce
 *   söylemek içindir; kararı sunucu verir (`renamed_from`).
 */
import {
  apiOperationUpdateInMethodValues,
  apiParamInItemsAnyOf0Values,
  apiParamInTypeAnyOf0Values,
} from "@/lib/api-types.gen"
import { nonNullValues } from "@/lib/enum-map"
import { k } from "@/lib/i18n"
import { isRecord, oneOf } from "@/lib/lookup"
import {
  type BodyIssue,
  bodyFields,
  type JsonSchema,
  parseBody,
  type ParsedBody,
  stripSamples,
  withFieldEdits,
} from "./body-fields"
import type { CurlDraft } from "./curl-import"
import type { OperationFormValues } from "./schemas"
import type { ApiKind, ApiOperation, ApiOperationInput } from "./types"

/** Formdaki parametre türü; liste öğesinin türüyle birlikte. Boş: formun gösteremediği şema, olduğu gibi kalır. */
export const PARAM_TYPES = [
  "string",
  "integer",
  "number",
  "boolean",
  "array:string",
  "array:integer",
  "array:number",
  "",
] as const

export type Method = ApiOperationInput["method"]
export type ParamType = (typeof PARAM_TYPES)[number]
export type ParamDraft = OperationFormValues["params"][number]
export type BodyFieldDraft = OperationFormValues["body_fields"][number]
type ApiParam = NonNullable<ApiOperation["parameters"]>[number]
type Example = ApiParam["example"]

const SCALARS = nonNullValues(apiParamInTypeAnyOf0Values)
const ITEMS = nonNullValues(apiParamInItemsAnyOf0Values)

export const BODY_ISSUES: Record<BodyIssue, string> = {
  invalid_json: k("JSON okunamadı. Virgül, tırnak ve parantezleri kontrol et."),
  not_container: k("Gövde bir nesne { } ya da liste [ ] olmalı."),
  too_deep: k("Gövde çok derin. İç içe yapıyı sadeleştir."),
  unsupported_ref: k("Şemada $ref var. Başvurulan tanımı yerine yazıp yeniden yapıştır."),
}

const plain = (text: string) => text.trim().replace(/\s+/g, " ")

/** Açıklamanın eksik karakteri; boşluklar sunucudaki gibi sadeleşir. Değişmeyen açıklama (belgeden kısa gelmiş
 * olabilir) olduğu gibi kabul edilir. */
export const missingLength = (text: string, min: number, current: string | undefined) =>
  current !== undefined && plain(text) === plain(current) ? 0 : Math.max(0, min - plain(text).length)

/** Yöntemin kendi sınıfı; yönetici yalnızca daraltabilir. */
export const defaultKind = (method: Method): ApiKind =>
  method === "get" || method === "head" ? "read" : method === "delete" ? "destructive" : "write"

/** Sunucunun vereceği ad (çakışırsa sonuna sayı ekler). */
export const expectedName = (method: Method, path: string) =>
  `${method}_${path}`
    .replace(/[^A-Za-z0-9_]+/g, "_")
    .replace(/_+/g, "_")
    .replace(/^_|_$/g, "")
    .slice(0, 64)

// --- parametreler ---------------------------------------------------------------------------------------------

export const emptyParam = (name = "", location: ParamDraft["in"] = "query"): ParamDraft => ({
  name,
  in: location,
  type: "string",
  required: location === "path",
  description: "",
  example: "",
})

const pathNames = (path: string) => [...new Set([...path.matchAll(/\{([^{}/]+)\}/g)].map((m) => m[1]))]

/** Yolda yeni görülen `{ad}` parametreleri; bilinen (yoldan geçici silinmiş olan da) yeniden eklenmez. */
export const missingPathParams = (path: string, params: ParamDraft[]): ParamDraft[] =>
  pathNames(path)
    .filter((name) => !params.some((p) => p.in === "path" && p.name === name))
    .map((name) => emptyParam(name, "path"))

/** Gönderilecek parametreler: sorgudakiler ve yolda geçenler. */
export function usedParams<P extends { name: string; in: ParamDraft["in"] }>(v: { path: string; params: P[] }): P[] {
  const names = pathNames(v.path)
  return v.params.filter((p) => p.in === "query" || names.includes(p.name))
}

const typeOfParam = ({ type, items }: ApiParam): ParamType =>
  PARAM_TYPES.find((x) => x === (type === "array" ? `array:${items ?? "string"}` : type)) ?? ""

/** Örnek değer parametrenin (listede öğenin) türünde; boş metin `null`, uymayan metin `undefined`. */
export function exampleValue(text: string, type: ParamType): Exclude<Example, undefined> | undefined {
  const value = text.trim()
  if (!value) return null
  const scalar = type.replace("array:", "")
  if (scalar === "boolean") return value === "true" ? true : value === "false" ? false : undefined
  if (scalar !== "integer" && scalar !== "number") return value
  const number = Number(value)
  if (!Number.isFinite(number)) return undefined
  return scalar === "number" || Number.isSafeInteger(number) ? number : undefined
}

function paramBody(p: ParamDraft, current: ApiOperation | null): NonNullable<ApiOperationInput["params"]>[number] {
  const kept = current?.parameters?.find((x) => x.name === p.name && x.location === p.in)
  const untouched = p.type === "" && kept?.example != null && String(kept.example) === p.example
  const list = p.type.startsWith("array:")
  const itemType = p.type.slice("array:".length)
  return {
    name: p.name.trim(),
    in: p.in,
    type: list ? "array" : (SCALARS.find((x) => x === p.type) ?? null),
    items: list ? (ITEMS.find((x) => x === itemType) ?? null) : null,
    required: p.in === "path" || p.required,
    description: p.description.trim(),
    example: untouched ? kept.example : (exampleValue(p.example, p.type) ?? null),
  }
}

// --- gövde ----------------------------------------------------------------------------------------------------

const print = (schema: JsonSchema) => JSON.stringify(schema, null, 2)

/** Yöntem gövde alır mı; belgeden gövdeli gelen GET ucunun gövdesi de düzenlemede kaybolmaz. */
export const takesBody = (method: Method, current: ApiOperation | null) =>
  !["get", "head", "delete"].includes(method) || (current?.method === method && !!current.body_schema)

/** Metnin gövdesi; kayıtlı şemanın dokunulmamış metni yeniden yorumlanmaz, kendisi döner. */
export function readBody(text: string, current: ApiOperation | null): ParsedBody {
  const saved = current?.body_schema
  return saved && text === print(saved) ? { kind: "schema", schema: saved } : parseBody(text)
}

function schemaOfFields(fields: BodyFieldDraft[]): JsonSchema {
  const required = fields.filter((f) => f.required).map((f) => f.name.trim())
  const properties = fields.map((f): [string, JsonSchema] => {
    const description = f.description.trim()
    const type = f.type.startsWith("array:")
      ? { type: "array", items: { type: f.type.slice("array:".length) } }
      : { type: f.type }
    return [f.name.trim(), { ...type, ...(description ? { description } : {}) }]
  })
  return { type: "object", properties: Object.fromEntries(properties), ...(required.length ? { required } : {}) }
}

type BodyValues = Pick<OperationFormValues, "method" | "body_mode" | "body_text" | "body_edits" | "body_fields">

/** Gönderilecek gövde şeması; gövdesiz ya da okunamayan metinde `null`. */
export function bodySchema(v: BodyValues, current: ApiOperation | null): JsonSchema | null {
  if (!takesBody(v.method, current)) return null
  if (v.body_mode === "fields") return v.body_fields.length ? schemaOfFields(v.body_fields) : null
  const body = readBody(v.body_text, current)
  return body.kind === "example" || body.kind === "schema" ? withFieldEdits(body.schema, v.body_edits) : null
}

/** Anahtar sırası önemsiz, liste sırası önemli (sunucunun kanonik özeti gibi). */
function canonical(value: unknown): string {
  return JSON.stringify(value, (_key, v: unknown) =>
    isRecord(v) ? Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : 1))) : v
  )
}

/** Gövde alan alan gösterilebiliyorsa satırları; kayıp olacaksa (iç içe, seçenekli, ek kurallı) `null`. */
export function flatFields(schema: JsonSchema | null): BodyFieldDraft[] | null {
  if (!schema) return []
  const rows = bodyFields(schema).map((f): BodyFieldDraft | null => {
    const { name, required, description } = f
    if (f.type === "array")
      return f.items === "string" || f.items === "integer" || f.items === "number"
        ? { name, type: `array:${f.items}`, required, description }
        : null
    return f.type === "any" || f.type === "object" ? null : { name, type: f.type, required, description }
  })
  const flat = rows.filter((r) => r !== null)
  return flat.length === rows.length && canonical(schemaOfFields(flat)) === canonical(schema) ? flat : null
}

/** JSON ↔ alan alan: gövde kaybolmadan öteki biçime geçer; geçemiyorsa `null`. */
export function switchedBody(
  v: BodyValues,
  current: ApiOperation | null
): Pick<OperationFormValues, "body_mode" | "body_text" | "body_edits" | "body_fields"> | null {
  if (v.body_mode === "fields") {
    const schema = bodySchema(v, current)
    return { body_mode: "json", body_text: schema ? print(schema) : "", body_edits: {}, body_fields: [] }
  }
  if (readBody(v.body_text, current).kind === "issue") return null
  const fields = flatFields(bodySchema(v, current))
  return fields && { body_mode: "fields", body_text: "", body_edits: {}, body_fields: fields }
}

// --- form ↔ istek ---------------------------------------------------------------------------------------------

export function operationForm(op: ApiOperation | null): OperationFormValues {
  const method = op?.method
  return {
    method: oneOf(apiOperationUpdateInMethodValues, method) ? method : "get",
    path: op?.path ?? "",
    description: op?.description ?? "",
    kind: op?.kind ?? "read",
    params: (op?.parameters ?? []).map((p) => ({
      name: p.name,
      in: p.location,
      type: typeOfParam(p),
      required: p.required,
      description: p.description,
      example: p.example == null ? "" : String(p.example),
    })),
    body_mode: "json",
    body_text: op?.body_schema ? print(op.body_schema) : "",
    body_edits: {},
    body_fields: [],
    body_required: op?.body_schema ? !!op.body_required : true,
    open: null,
  }
}

/** cURL taslağı → form değerleri; açıklama ve açıklık korunur. */
export function formOfCurl(draft: CurlDraft, form: OperationFormValues): OperationFormValues {
  const query = draft.query.map((q): ParamDraft => {
    const item = q.type === "boolean" ? "string" : q.type // listede evet / hayır türü yok
    return { ...emptyParam(q.name), type: q.list ? `array:${item}` : q.type }
  })
  return {
    ...form,
    method: draft.method,
    kind: defaultKind(draft.method),
    path: draft.path,
    params: [...missingPathParams(draft.path, []), ...query],
    body_mode: "json",
    body_text: draft.body ? print(draft.body) : "",
    body_edits: {},
    body_fields: [],
    body_required: true,
  }
}

export function operationBody(v: OperationFormValues, current: ApiOperation | null): ApiOperationInput {
  const body = bodySchema(v, current)
  return {
    method: v.method,
    path: v.path.trim(),
    description: v.description.trim(),
    kind: v.kind,
    params: usedParams(v).map((p) => paramBody(p, current)),
    body,
    body_required: body !== null && v.body_required,
  }
}

type Input = { name: string; in: string; type: string | null; items?: string | null; required: boolean }

/** Açıklama ve örnek girdiyi değiştirmez; parametre sırası önemsiz. */
const inputs = (params: Input[], body: JsonSchema | null, required: boolean) =>
  canonical({
    params: params
      .map((p) => canonical([p.name, p.in, p.type, p.type === "array" ? p.items : null, p.required]))
      .sort(),
    body: body && stripSamples(body),
    required: body !== null && required,
  })

/** Kayıt ucun anlamını değiştirir mi: yöntem, yol, sınıf; yazan uçta parametre ve gövde de. */
export function changesMeaning(current: ApiOperation, next: ApiOperationInput): boolean {
  if (current.method !== next.method || current.path !== next.path || current.kind !== next.kind) return true
  if (current.kind === "read") return false
  const saved = (current.parameters ?? []).map((p) => ({ ...p, in: p.location }))
  return (
    inputs(saved, current.body_schema ?? null, !!current.body_required) !==
    inputs(next.params ?? [], next.body ?? null, next.body_required)
  )
}
