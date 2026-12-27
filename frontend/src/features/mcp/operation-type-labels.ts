/** Uç formundaki ve önizlemedeki tür adları. */
import type { BodyField, FieldType } from "@/features/mcp/body-fields"
import type { ParamType } from "@/features/mcp/operation-draft"
import { k, translate } from "@/lib/i18n"

export const PARAM_LABELS: Record<ParamType, string> = {
  string: k("Metin"),
  integer: k("Tam sayı"),
  number: k("Sayı"),
  boolean: k("Evet / hayır"),
  "array:string": k("Metin listesi"),
  "array:integer": k("Tam sayı listesi"),
  "array:number": k("Sayı listesi"),
  "": k("Belgedeki biçim"),
}

const FIELD_LABELS: Record<FieldType, string> = {
  string: k("Metin"),
  integer: k("Tam sayı"),
  number: k("Sayı"),
  boolean: k("Evet / hayır"),
  object: k("Nesne"),
  array: k("Liste"),
  any: k("Serbest"),
}

/** Gövde alanının okunur türü: seçenekler, liste öğesi ya da tek tür. */
export function fieldTypeText({ type, items, options }: BodyField): string {
  if (options.length) return translate("Seçenek: {{options}}", { options: options.join(", ") })
  if (type !== "array" || !items) return translate(FIELD_LABELS[type])
  if (items === "object") return translate("Nesne listesi")
  if (items === "string" || items === "integer" || items === "number") return translate(PARAM_LABELS[`array:${items}`])
  return translate(FIELD_LABELS.array)
}
