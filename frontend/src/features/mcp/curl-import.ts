/**
 * Yapıştırılan cURL örneği → uç taslağı (ARC): yöntem, yol, sorgu parametresi adları ve gövdenin şeması.
 *
 * Tarayıcıda çözülür, sunucuya gitmez. Sonuç değer taşımaz: başlık, kullanıcı bilgisi, çerez ve belirteç hiç okunmaz;
 * sorgu ve gövdeden yalnız ad ve tür alınır; hata da metni yinelemez. Tek istisna yolun kendisidir (içinde anahtar
 * olabilir, `pathLooksSecret`). Çağıran ham metni ayrıştırdıktan sonra tutmaz.
 */
import type { components } from "@/lib/api-types.gen"
import { bodyFromExample, type JsonSchema } from "./body-fields"

type Method = Extract<components["schemas"]["ApiManualOperationIn"]["method"], "get" | "post" | "put" | "patch">

export interface CurlQueryParam {
  name: string
  type: "string" | "integer" | "boolean"
  /** Adreste birden çok kez geçiyor. */
  list: boolean
}

export interface CurlDraft {
  method: Method
  /** Temel adrese göre yol. */
  path: string
  query: CurlQueryParam[]
  body: JsonSchema | null
  /** Örnek başka bir adrese ait; yol yine de alınır ama kontrol edilmeli. */
  outsideBase: boolean
}

export type CurlIssue =
  | "unreadable" // tırnak kapanmamış ya da curl komutu değil
  | "no_url"
  | "unsupported_method" // DELETE, HEAD ve ötekiler araç olarak açılamaz
  | "unsupported_body" // JSON olmayan gövde: form, dosya
  | "body_in_get"

export type CurlResult = { ok: true; draft: CurlDraft } | { ok: false; issue: CurlIssue }

const METHODS: readonly Method[] = ["get", "post", "put", "patch"]

/** Değer alan kısa seçenekler (`man curl`): değeri adres sanılmasın diye bilinmeli. */
const SHORT_WITH_VALUE = "AbcCdDeEFHhKmoPQrtTuUwxXyYz"
const LONG_WITH_VALUE = new Set(
  (
    "abstract-unix-socket aws-sigv4 cacert capath cert cert-type ciphers config connect-timeout connect-to cookie " +
    "cookie-jar data data-ascii data-binary data-raw data-urlencode dns-servers doh-url form form-string header " +
    "interface json key key-type limit-rate local-port max-filesize max-redirs max-time noproxy oauth2-bearer output " +
    "output-dir pass pinnedpubkey preproxy proxy proxy-header proxy-user range referer request request-target resolve " +
    "retry retry-delay retry-max-time socks4 socks4a socks5 socks5-hostname stderr tls-max tls13-ciphers trace " +
    "trace-ascii unix-socket upload-file url url-query user user-agent write-out"
  ).split(" ")
)
const SHORT_NAMES: Readonly<Record<string, string>> = {
  d: "data",
  F: "form",
  G: "get",
  I: "head",
  T: "upload-file",
  X: "request",
}
const COMMAND_END = new Set(["|", "||", "&&", "&", ";", ">", ">>"])

// --- kabuk sözcükleri -----------------------------------------------------------------------------------------

const ANSI_ESCAPES: Readonly<Record<string, string>> = { n: "\n", r: "\r", t: "\t" }

/** Komut → sözcükler: '…', "…", $'…', ters bölü ve satır devamı. Kapanmamış tırnakta null. */
function shellWords(text: string): string[] | null {
  const words: string[] = []
  let word: string | null = null
  let i = 0
  const add = (s: string) => (word = (word ?? "") + s)
  while (i < text.length) {
    const c = text[i]
    const ansi = c === "$" && text[i + 1] === "'"
    if (c === "'" || c === '"' || ansi) {
      const quote = ansi ? "'" : c
      const escapes = ansi || c === '"'
      i += ansi ? 2 : 1
      add("")
      while (i < text.length && text[i] !== quote) {
        const next = text[i + 1]
        if (escapes && text[i] === "\\" && next !== undefined) {
          const unicode = ansi && next === "u" ? /^[0-9a-fA-F]{4}/.exec(text.slice(i + 2))?.[0] : undefined
          if (unicode) add(String.fromCharCode(parseInt(unicode, 16)))
          else if (ansi) add(ANSI_ESCAPES[next] ?? next)
          else if (next !== "\n") add('"\\$`'.includes(next) ? next : `\\${next}`)
          i += 2 + (unicode?.length ?? 0)
        } else add(text[i++])
      }
      if (i >= text.length) return null
      i++
    } else if (c === "\\") {
      if (text[i + 1] !== "\n") add(text[i + 1] ?? "")
      i += 2
    } else if (/\s/.test(c)) {
      if (word !== null) words.push(word)
      word = null
      i++
    } else {
      add(c)
      i++
    }
  }
  if (word !== null) words.push(word)
  return words
}

// --- seçenekler -----------------------------------------------------------------------------------------------

/** Seçenek (uzun adıyla, değeriyle) ya da adres. */
type Argument = { option: string; value: string; unknown?: boolean } | { url: string }

function* argumentsOf(words: string[]): Generator<Argument> {
  let i = 0
  while (i < words.length) {
    const word = words[i++]
    if (COMMAND_END.has(word)) return
    if (word.startsWith("--")) {
      const option = word.slice(2)
      const takesValue = LONG_WITH_VALUE.has(option)
      yield { option, value: takesValue ? (words[i++] ?? "") : "", unknown: !takesValue }
    } else if (word.length > 1 && word.startsWith("-")) {
      // Bitişik kısa seçenekler: -sSL, -XPOST, -d'{…}'
      for (let j = 1; j < word.length; j++) {
        const takesValue = SHORT_WITH_VALUE.includes(word[j])
        const value = takesValue ? word.slice(j + 1) || (words[i++] ?? "") : ""
        yield { option: SHORT_NAMES[word[j]] ?? word[j], value }
        if (takesValue) break
      }
    } else yield { url: word }
  }
}

interface Command {
  /** Adres olabilecek sözcükler, sırayla */
  urls: string[]
  /** Değer alıp almadığı bilinmeyen uzun seçenek var: adreslerden biri onun değeri olabilir */
  unsure: boolean
  method: string | null
  /** Gövde parçaları; `--json` parçaları bitişik, `--data` parçaları `&` ile birleşir. */
  data: string[]
  json: boolean
  /** Adrese eklenen `ad=değer` parçaları (`--url-query`). */
  query: string[]
  /** `--data-urlencode`: `-G` ile sorgu, tek başına form gövdesi. */
  encoded: string[]
  asQuery: boolean
  /** JSON olmayan gövde: form, dosya, dosyadan okunan veri. */
  otherBody: boolean
}

const DATA_OPTIONS = ["json", "data", "data-ascii", "data-binary", "data-raw"]
const OTHER_BODY = ["form", "form-string", "upload-file"]

function readCommand(words: string[]): Command {
  const cmd: Command = {
    urls: [],
    unsure: false,
    method: null,
    data: [],
    json: false,
    query: [],
    encoded: [],
    asQuery: false,
    otherBody: false,
  }
  for (const arg of argumentsOf(words)) {
    if ("url" in arg) {
      cmd.urls.push(arg.url)
      continue
    }
    cmd.unsure ||= arg.unknown ?? false
    if (arg.option === "url") cmd.urls.push(arg.value)
    else if (arg.option === "request") cmd.method = arg.value.toLowerCase()
    else if (arg.option === "head") cmd.method ??= "head"
    else if (arg.option === "get") cmd.asQuery = true
    else if (arg.option === "url-query") cmd.query.push(arg.value)
    else if (arg.option === "data-urlencode") cmd.encoded.push(arg.value)
    else if (OTHER_BODY.includes(arg.option)) cmd.otherBody = true
    else if (DATA_OPTIONS.includes(arg.option)) {
      if (arg.value.startsWith("@") && arg.option !== "data-raw") cmd.otherBody = true
      cmd.json ||= arg.option === "json"
      cmd.data.push(arg.value)
    }
  }
  return cmd
}

// --- taslak ---------------------------------------------------------------------------------------------------

function parseUrl(text: string): URL | null {
  if (!/^https?:\/\//i.test(text)) return null
  return URL.canParse(text) ? new URL(text) : null
}

/** Baştaki sıfırı anlamlı olan kod ve telefon sayı sayılmaz. */
const INTEGER = /^-?(0|[1-9]\d{0,14})$/

/** Yalnız `ad=değer` parçaları: `=` taşımayan parça adsız bir değer (belki anahtar) olabilir, ad sayılmaz. Kodlanacak
 * parça bölünmez: değerindeki `&`'den sonrası da ad sanılmaz. */
function queryPairs(url: URL, cmd: Command): [name: string, value: string][] {
  const parts = [url.search.slice(1), ...cmd.query, ...(cmd.asQuery ? cmd.data : [])].flatMap((q) => q.split("&"))
  const named = [...parts, ...(cmd.asQuery ? cmd.encoded : [])].filter((p) => p.indexOf("=") > 0)
  return named.map((part) => {
    const at = part.indexOf("=")
    const [name] = new URLSearchParams(part.slice(0, at)).keys()
    return [name, part.slice(at + 1)]
  })
}

function queryParams(pairs: [name: string, value: string][]): CurlQueryParam[] {
  return [...new Set(pairs.map(([name]) => name))].map((name) => {
    const values = pairs.filter(([n]) => n === name).map(([, value]) => value)
    const type = values.every((v) => INTEGER.test(v))
      ? "integer"
      : values.every((v) => v === "true" || v === "false")
        ? "boolean"
        : "string"
    return { name, type, list: values.length > 1 }
  })
}

/** Yol temel adrese göre; `{ad}` yer tutucuları okunur kalır. */
function relativePath(url: URL, baseUrl: string): { path: string; outsideBase: boolean } {
  const base = parseUrl(baseUrl)
  const prefix = base?.pathname.replace(/\/+$/, "") ?? ""
  const below = url.pathname === prefix || url.pathname.startsWith(`${prefix}/`)
  const path = (below ? url.pathname.slice(prefix.length) : url.pathname) || "/"
  return {
    path: path.replace(/%7B/gi, "{").replace(/%7D/gi, "}"),
    outsideBase: base !== null && (!below || base.origin !== url.origin),
  }
}

/** İsteğin adresi; belirsizse temel adrese ait olan, o da yoksa tahmin edilmez. */
function requestUrl({ urls, unsure }: Command, baseUrl: string): URL | CurlIssue {
  const found = (unsure ? urls : urls.slice(0, 1)).map(parseUrl).filter((url) => url !== null)
  if (found.length === 0) return "no_url"
  if (found.length === 1) return found[0]
  return found.find((url) => !relativePath(url, baseUrl).outsideBase) ?? "unreadable"
}

const fail = (issue: CurlIssue): CurlResult => ({ ok: false, issue })

function bodySchema(cmd: Command): JsonSchema | null | CurlIssue {
  if (cmd.otherBody || (cmd.encoded.length > 0 && !cmd.asQuery)) return "unsupported_body"
  const text = cmd.asQuery ? "" : cmd.data.join(cmd.json ? "" : "&")
  if (!text.trim()) return null
  try {
    const body = bodyFromExample(JSON.parse(text))
    return body.kind === "example" ? body.schema : "unsupported_body"
  } catch {
    return "unsupported_body"
  }
}

export function parseCurl(text: string, baseUrl: string): CurlResult {
  const words = shellWords(text.replaceAll("\r\n", "\n").trim())
  const start = words?.findIndex((w) => /^curl(\.exe)?$/i.test(w)) ?? -1
  if (!words || start < 0) return fail("unreadable")
  const cmd = readCommand(words.slice(start + 1))
  const url = requestUrl(cmd, baseUrl)
  if (typeof url === "string") return fail(url)

  const body = bodySchema(cmd)
  if (typeof body === "string") return fail(body)
  const name = cmd.method ?? (cmd.data.length > 0 && !cmd.asQuery ? "post" : "get")
  const method = METHODS.find((m) => m === name)
  if (!method) return fail("unsupported_method")
  if (method === "get" && body) return fail("body_in_get")

  const query = queryParams(queryPairs(url, cmd))
  return { ok: true, draft: { method, ...relativePath(url, baseUrl), query, body } }
}

/** Yolun bir parçası anahtara benziyor mu (`/bot<anahtar>/…`): yol modele ve kurum yöneticilerine görünür, formda
 * uyarılır. Uzun rastgele parça ya da `ad:anahtar`; kısa kimlik ve sözcüklerden oluşan ad sayılmaz. */
export function pathLooksSecret(path: string): boolean {
  return path
    .split("/")
    .filter((part) => !part.includes("{"))
    .some(
      (part) =>
        /\d:[\w-]{8,}/.test(part) ||
        part
          .split(/[^A-Za-z0-9]+/)
          .some((run) => run.length >= 32 || (run.length >= 16 && /\d/.test(run) && /[a-z]/i.test(run)))
    )
}
