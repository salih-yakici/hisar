/** Örnek üreticilerinin ortak parçaları (MH): müşteriye gösterilen her API örneği buradan kurulur. Anahtar koda
 * gömülmez, ortam değişkeninden okunur; değişkenin adı müşteriye görünen marka adıyla (ADR-090 ek 3, K5). */

/** Bir örneğin üç dili (curl · Python · TypeScript). */
export interface Snippets {
  curl: string
  python: string
  typescript: string
}

/** Anahtarın okunduğu ortam değişkeni. */
export const KEY_ENV = "FABREON_API_KEY"
/** Anahtar değeri gereken yerde yer tutucu (örnek görünümlü sahte anahtar değil, S7). */
export const KEY_PLACEHOLDER = "sk-…"

/** Model adı yüklenmemiş ya da görülemiyorsa (izin yok) örnekte yer tutucu. */
export const MODEL_PLACEHOLDER = "<model>"

/** JSON dizgesi Python ve TS'de de geçerli bir dizge değişmezi (kaçışlar aynı). */
export const str = (s: string) => JSON.stringify(s)

/** curl gövdesi tek tırnak içinde: içerideki ' kabukta '\'' olur. */
export const shellQuote = (s: string) => `'${s.replaceAll("'", `'\\''`)}'`

/** curl yetki başlığı satırı. */
export const curlAuth = `-H "Authorization: Bearer $${KEY_ENV}"`

/** Python istemci başlığı: kendi başına çalışır (`import os`). */
export const pyClient = (base: string) => `import os

from openai import OpenAI

client = OpenAI(base_url=${str(base)}, api_key=os.environ["${KEY_ENV}"])
`

/** TypeScript istemci başlığı (ESM, üst düzey await). */
export const tsClient = (base: string) => `import OpenAI from "openai"

const client = new OpenAI({ baseURL: ${str(base)}, apiKey: process.env.${KEY_ENV} })
`

/** JSON gövdeli curl isteği; `tail` gövdeden sonraki satırlar (ör. ` \\\n  -o ses.wav`). */
export function curlJson(base: string, path: string, body: unknown, tail = ""): string {
  const json = JSON.stringify(body, null, 2).replaceAll("\n", "\n  ")
  return `curl ${base}${path} \\
  ${curlAuth} \\
  -H "Content-Type: application/json" \\
  -d ${shellQuote(json)}${tail}`
}

/** Python sayı değişmezi: tamsayı alan dışında kesirli yazılır (0 → 0.0). */
export const pyNumber = (v: number, integer = false) => (integer || !Number.isInteger(v) ? String(v) : v.toFixed(1))
