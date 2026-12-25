/**
 * İstek gövdesi (ARC): yapıştırılan JSON örneği ya da JSON Şeması → aracın gövde şeması ve formdaki alan satırları.
 *
 * - Örnekten yalnız alan adları ve türleri çıkar; değerler şemaya hiçbir biçimde girmez. Şemadaki `example`,
 *   `examples` ve `default` her derinlikte atılır; bu adı taşıyan gerçek alan (`properties.example`) kalır.
 * - Türü örnekten okunamayan alan (`null`, boş liste, öğeden öğeye değişen tür) zorunlu başlamaz: türü bilinmeyen
 *   zorunlu alan modeli değer uydurmaya iter.
 * - Satırlar her zaman gönderilecek şemadan okunur: ekranda görünen ile kaydedilen aynıdır.
 */
import { isRecord } from "@/lib/lookup"

export type JsonSchema = Record<string, unknown>

/** Metin okunamadı ya da araca verilemez; ileti ekranda. */
export type BodyIssue = "invalid_json" | "not_container" | "too_deep" | "unsupported_ref"

export type ParsedBody =
  { kind: "empty" } | { kind: "issue"; issue: BodyIssue } | { kind: "example" | "schema"; schema: JsonSchema }

const TYPES = ["string", "integer", "number", "boolean", "object", "array"] as const
/** `any`: türü bilinmiyor ya da tek bir türle anlatılamıyor. */
export type FieldType = (typeof TYPES)[number] | "any"

export interface BodyField {
  /** Alanın şemadaki yeri (JSON Pointer): düzenlemelerin anahtarı, adında nokta olan alanda da tekildir. */
  pointer: string
  name: string
  /** Okunur yol, ör. `satirlar[].miktar`. */
  path: string
  depth: number
  type: FieldType
  /** Listede öğenin türü. */
  items: FieldType | null
  /** Şemadaki seçenekler (`enum`); yoksa boş. */
  options: string[]
  required: boolean
  description: string
}

/** Formda elle değiştirilen alan bilgisi, `BodyField.pointer` anahtarıyla. */
export type FieldEdits = Readonly<Record<string, { required?: boolean; description?: string }>>

/** Daha derin gövde elle doldurulamaz; özyinelemeli dolaşımı da sınırlar. */
const DEPTH_MAX = 20

/** Altındaki anahtarlar alan / tanım adıdır, şema anahtar sözcüğü değil. */
const NAME_MAPS = new Set(["properties", "patternProperties", "$defs", "definitions", "dependentSchemas"])
/** Altındaki değerler şema değil, veridir. */
const DATA_KEYS = new Set(["enum", "const", "required"])
const EXAMPLE_KEYS = new Set(["example", "examples", "default"])

const isContainer = (v: unknown): v is object => Array.isArray(v) || isRecord(v)

function tooDeep(value: unknown): boolean {
  let level = [value]
  for (let depth = 0; level.length > 0; depth++) {
    if (depth > DEPTH_MAX) return true
    level = level.flatMap((v) => (isContainer(v) ? Object.values(v) : [])).filter(isContainer)
  }
  return false
}

// --- örnek → şema ---------------------------------------------------------------------------------------------

function kindOf(samples: unknown[]): FieldType {
  const kinds = new Set(
    samples.map((v): FieldType => {
      if (Array.isArray(v)) return "array"
      if (typeof v === "number") return Number.isInteger(v) ? "integer" : "number"
      if (typeof v === "string") return "string"
      return typeof v === "boolean" ? "boolean" : "object"
    })
  )
  if (kinds.size === 2 && kinds.has("integer") && kinds.has("number")) return "number"
  const [only] = kinds
  return kinds.size === 1 ? only : "any"
}

/** Değer alanın türünü söylüyor mu: `null` ve boş liste söylemez. */
const isTelling = (v: unknown) => v !== null && !(Array.isArray(v) && v.length === 0)

/** Aynı yerde görülen bütün değerlerden tek şema: listede bütün öğeler, tek değerde yalnız o değer. */
function schemaOf(samples: unknown[]): JsonSchema {
  const known = samples.filter((v) => v !== null)
  const type = kindOf(known)
  if (type === "any") return {}
  if (type === "array") return { type, items: schemaOf(known.filter(Array.isArray).flat()) }
  if (type !== "object") return { type }
  const objects = known.filter(isRecord)
  const names = [...new Set(objects.flatMap((o) => Object.keys(o)))]
  const required: string[] = []
  const properties = names.map((name): [string, JsonSchema] => {
    const values = objects.filter((o) => Object.hasOwn(o, name)).map((o) => o[name])
    const schema = schemaOf(values)
    if (values.length === objects.length && values.every(isTelling) && "type" in schema) required.push(name)
    return [name, schema]
  })
  return { type, properties: Object.fromEntries(properties), ...(required.length ? { required } : {}) }
}

/** Örnek gövdenin şeması; gövde nesne ya da liste olmalı. */
export function bodyFromExample(value: unknown): ParsedBody {
  if (!isContainer(value)) return { kind: "issue", issue: "not_container" }
  if (tooDeep(value)) return { kind: "issue", issue: "too_deep" }
  return { kind: "example", schema: schemaOf([value]) }
}

// --- yapıştırılan şema ----------------------------------------------------------------------------------------

/** `type` adlı alanı olan sıradan bir örnek şema sanılmaz: alanları da şema biçiminde olmalı. */
function isJsonSchema(value: JsonSchema): boolean {
  if (value.type === "object" && isRecord(value.properties)) return Object.values(value.properties).every(isRecord)
  if (value.type === "array" && isRecord(value.items)) return true
  return typeof value.$schema === "string" && (value.type === "object" || value.type === "array")
}

/** Şemanın her düğümünü, alan adlarına ve veriye dokunmadan dönüştürür. */
function mapSchema(node: unknown, change: (node: JsonSchema) => JsonSchema): unknown {
  if (Array.isArray(node)) return node.map((n) => mapSchema(n, change))
  if (!isRecord(node)) return node
  const inner = ([key, value]: [string, unknown]): [string, unknown] => {
    if (DATA_KEYS.has(key)) return [key, value]
    if (NAME_MAPS.has(key) && isRecord(value))
      return [key, Object.fromEntries(Object.entries(value).map(([name, n]) => [name, mapSchema(n, change)]))]
    return [key, mapSchema(value, change)]
  }
  return Object.fromEntries(Object.entries(change(node)).map(inner))
}

const withoutExamples = (node: JsonSchema): JsonSchema =>
  Object.fromEntries(Object.entries(node).filter(([key]) => !EXAMPLE_KEYS.has(key) && key !== "$schema"))

/** Şemanın örnek ve varsayılan değerleri atılmış hâli (sunucunun anlam karşılaştırmasıyla aynı). */
export const stripSamples = (schema: JsonSchema): unknown => mapSchema(schema, withoutExamples)

/** JSON Şemasının araca verilecek hâli. `$ref` gövde araç şemasının içine girince boşa düşer; kabul edilmez. */
function bodyFromSchema(value: JsonSchema): ParsedBody {
  let hasRef = false
  const schema = mapSchema(value, (node) => {
    hasRef ||= typeof node.$ref === "string"
    return withoutExamples(node)
  })
  if (hasRef) return { kind: "issue", issue: "unsupported_ref" }
  return isRecord(schema) ? { kind: "schema", schema } : { kind: "issue", issue: "not_container" }
}

/** Formdaki metin: boş, JSON örneği ya da JSON Şeması. */
export function parseBody(text: string): ParsedBody {
  if (!text.trim()) return { kind: "empty" }
  let value: unknown
  try {
    value = JSON.parse(text)
  } catch {
    return { kind: "issue", issue: "invalid_json" }
  }
  if (tooDeep(value)) return { kind: "issue", issue: "too_deep" }
  return isRecord(value) && isJsonSchema(value) ? bodyFromSchema(value) : bodyFromExample(value)
}

// --- alan satırları -------------------------------------------------------------------------------------------

const nameList = (v: unknown): string[] => (Array.isArray(v) ? v.filter((n) => typeof n === "string") : [])

const pointerTo = (parent: string, name: string) =>
  `${parent}/properties/${name.replaceAll("~", "~0").replaceAll("/", "~1")}`

/** Elle değiştirilen zorunluluk ve açıklamalar uygulanmış şema; artık olmayan alanın düzenlemesi atlanır. */
export function withFieldEdits(schema: JsonSchema, edits: FieldEdits, pointer = ""): JsonSchema {
  const out = { ...schema }
  if (isRecord(schema.items)) out.items = withFieldEdits(schema.items, edits, `${pointer}/items`)
  if (!isRecord(schema.properties)) return out
  let required = nameList(schema.required)
  const properties = Object.entries(schema.properties).map(([name, child]): [string, unknown] => {
    if (!isRecord(child)) return [name, child]
    const at = pointerTo(pointer, name)
    const edit = Object.hasOwn(edits, at) ? edits[at] : {}
    if (edit.required !== undefined && edit.required !== required.includes(name)) {
      required = required.filter((n) => n !== name)
      if (edit.required) required.push(name)
    }
    const field = withFieldEdits(child, edits, at)
    if (edit.description !== undefined) {
      const description = edit.description.trim()
      if (description) field.description = description
      else delete field.description
    }
    return [name, field]
  })
  out.properties = Object.fromEntries(properties)
  if (required.length) out.required = required
  else delete out.required
  return out
}

/** `["string", "null"]` gibi boş olabilen tür tek türdür. */
function typeOf(schema: unknown): FieldType {
  if (!isRecord(schema)) return "any"
  const names = Array.isArray(schema.type) ? schema.type.filter((n) => n !== "null") : [schema.type]
  return (names.length === 1 && TYPES.find((n) => n === names[0])) || "any"
}

/** Şemanın alanları, ekrandaki sırayla (iç içe alan üst alanının altında). Kök liste ise öğenin alanları. */
export function bodyFields(schema: JsonSchema, pointer = "", path = "", depth = 0): BodyField[] {
  if (isRecord(schema.items)) return bodyFields(schema.items, `${pointer}/items`, path && `${path}[]`, depth)
  if (!isRecord(schema.properties)) return []
  const required = nameList(schema.required)
  return Object.entries(schema.properties).flatMap(([name, child]) => {
    if (!isRecord(child)) return []
    const type = typeOf(child)
    const field: BodyField = {
      pointer: pointerTo(pointer, name),
      name,
      path: path ? `${path}.${name}` : name,
      depth,
      type,
      items: type === "array" ? typeOf(child.items) : null,
      options: Array.isArray(child.enum) ? child.enum.map(String) : [],
      required: required.includes(name),
      description: typeof child.description === "string" ? child.description : "",
    }
    return [field, ...bodyFields(child, field.pointer, field.path, depth + 1)]
  })
}
