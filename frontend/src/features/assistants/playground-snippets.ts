/** Playground "Kodu al": o anki ayarla çalışan OpenAI uyumlu örnekler. Model: sunucunun verdiği API adı
 * (infra/models.toml, ADR-026), rol değil. */
import { translate } from "@/lib/i18n"

export type SnippetTarget =
  { kind: "assistant"; modelName: string } | { kind: "model"; model: string; temperature: number; systemPrompt: string }

export interface Snippets {
  curl: string
  python: string
  typescript: string
}

/** JSON dizgesi Python ve TS'de de geçerli bir dizge değişmezi (kaçışlar aynı). */
const str = (s: string) => JSON.stringify(s)

/** curl gövdesi tek tırnak içinde: içerideki ' kabukta '\'' olur. */
const shellQuote = (s: string) => `'${s.replaceAll("'", `'\\''`)}'`

function messages(target: SnippetTarget) {
  const user = { role: "user", content: translate("Merhaba") }
  if (target.kind === "model" && target.systemPrompt.trim()) {
    return [{ role: "system", content: target.systemPrompt.trim() }, user]
  }
  return [user]
}

export function playgroundSnippets(baseUrl: string, target: SnippetTarget): Snippets {
  const model = target.kind === "assistant" ? target.modelName : target.model
  const msgs = messages(target)
  const temperature = target.kind === "model" ? target.temperature : undefined
  // Okunur gövde: her ileti tek satır (JSON.stringify girintisi iletileri dağıtır)
  const wireMsgs = msgs.map((m) => `    {"role": ${str(m.role)}, "content": ${str(m.content)}}`).join(",\n")
  const body = [
    "{",
    `  "model": ${str(model)},`,
    `  "messages": [\n${wireMsgs}\n  ]${temperature !== undefined ? "," : ""}`,
    ...(temperature !== undefined ? [`  "temperature": ${temperature}`] : []),
    "}",
  ].join("\n")

  const pyMsgs = msgs.map((m) => `        {"role": ${str(m.role)}, "content": ${str(m.content)}},`).join("\n")
  const tsMsgs = msgs.map((m) => `    { role: ${str(m.role)}, content: ${str(m.content)} },`).join("\n")
  const pyTemp = temperature !== undefined ? `\n    temperature=${temperature},` : ""
  const tsTemp = temperature !== undefined ? `\n  temperature: ${temperature},` : ""
  const pySources =
    target.kind === "assistant"
      ? `\n# ${translate("Kaynaklar: cevaptaki [1], [2] atıflarının dosya, bölüm ve sayfası")}\nprint((yanit.model_extra or {}).get("metadata", {}).get("sources", []))`
      : ""
  const tsSources =
    target.kind === "assistant"
      ? `\n// ${translate("Kaynaklar: cevaptaki [1], [2] atıflarının dosya, bölüm ve sayfası")}\nconsole.log((yanit as unknown as { metadata?: { sources?: unknown[] } }).metadata?.sources)`
      : ""

  return {
    curl: `curl ${baseUrl}/chat/completions \\
  -H "Authorization: Bearer $HISAR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d ${shellQuote(body)}`,
    python: `import os

from openai import OpenAI

client = OpenAI(base_url=${str(baseUrl)}, api_key=os.environ["HISAR_API_KEY"])

yanit = client.chat.completions.create(
    model=${str(model)},
    messages=[
${pyMsgs}
    ],${pyTemp}
)
print(yanit.choices[0].message.content)${pySources}`,
    typescript: `import OpenAI from "openai"

const client = new OpenAI({ baseURL: ${str(baseUrl)}, apiKey: process.env.HISAR_API_KEY })

const yanit = await client.chat.completions.create({
  model: ${str(model)},
  messages: [
${tsMsgs}
  ],${tsTemp}
})
console.log(yanit.choices[0].message.content)${tsSources}`,
  }
}
