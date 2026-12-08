/** Playground "Kodu al": o anki ayarla çalışan OpenAI uyumlu örnekler. Model: sunucunun verdiği API adı
 * (infra/models.toml, ADR-026), rol değil. */
import { translate } from "@/lib/i18n"

export type SnippetTarget = { kind: "assistant"; modelName: string }

interface Snippets {
  curl: string
  python: string
  typescript: string
}

/** JSON dizgesi Python ve TS'de de geçerli bir dizge değişmezi (kaçışlar aynı). */
const str = (s: string) => JSON.stringify(s)

/** curl gövdesi tek tırnak içinde: içerideki ' kabukta '\'' olur. */
const shellQuote = (s: string) => `'${s.replaceAll("'", `'\\''`)}'`

export function playgroundSnippets(baseUrl: string, target: SnippetTarget): Snippets {
  const model = target.modelName
  const user = { role: "user", content: translate("Merhaba") }
  // Okunur gövde: ileti tek satır (JSON.stringify girintisi iletiyi dağıtır)
  const body = [
    "{",
    `  "model": ${str(model)},`,
    `  "messages": [\n    {"role": "user", "content": ${str(user.content)}}\n  ]`,
    "}",
  ].join("\n")
  const pyMsgs = `        {"role": "user", "content": ${str(user.content)}},`
  const tsMsgs = `    { role: "user", content: ${str(user.content)} },`
  const pySources = `\n# ${translate("Kaynaklar: cevaptaki [1], [2] atıflarının dosya, bölüm ve sayfası")}\nprint((yanit.model_extra or {}).get("metadata", {}).get("sources", []))`
  const tsSources = `\n// ${translate("Kaynaklar: cevaptaki [1], [2] atıflarının dosya, bölüm ve sayfası")}\nconsole.log((yanit as unknown as { metadata?: { sources?: unknown[] } }).metadata?.sources)`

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
    ],
)
print(yanit.choices[0].message.content)${pySources}`,
    typescript: `import OpenAI from "openai"

const client = new OpenAI({ baseURL: ${str(baseUrl)}, apiKey: process.env.HISAR_API_KEY })

const yanit = await client.chat.completions.create({
  model: ${str(model)},
  messages: [
${tsMsgs}
  ],
})
console.log(yanit.choices[0].message.content)${tsSources}`,
  }
}

export const ASSISTANT_MODEL = "assistant:document-assistant"

/** `model`: güçlü modelin API adı (ör. hisar-qwen3.8-27b); yüklenene kadar yer tutucu. */
export function quickstartExamples(baseUrl: string, model: string) {
  const hello = JSON.stringify(translate("Merhaba"))
  return {
    curl: `curl ${baseUrl}/chat/completions \\
  -H "Authorization: Bearer $HISAR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "model": "${model}",
    "messages": [{"role": "user", "content": ${hello}}]
  }'`,
    python: `import os

from openai import OpenAI

client = OpenAI(base_url="${baseUrl}", api_key=os.environ["HISAR_API_KEY"])

yanit = client.chat.completions.create(
    model="${model}",
    messages=[{"role": "user", "content": ${hello}}],
)
print(yanit.choices[0].message.content)`,
    typescript: `import OpenAI from "openai"

const client = new OpenAI({ baseURL: "${baseUrl}", apiKey: process.env.HISAR_API_KEY })

const yanit = await client.chat.completions.create({
  model: "${model}",
  messages: [{ role: "user", content: ${hello} }],
})
console.log(yanit.choices[0].message.content)`,
    assistant: `curl ${baseUrl}/chat/completions \\
  -H "Authorization: Bearer $HISAR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "model": "${ASSISTANT_MODEL}",
    "messages": [{"role": "user", "content": ${JSON.stringify(translate("Yıllık izin kaç gün?"))}}]
  }'
# ${translate("Yanıtta metadata.sources: cevaptaki [1], [2] atıflarının dosya, bölüm ve sayfası.")}
# ${translate("Aramayı belirli koleksiyonlarla sınırlamak için:")} "metadata": {"collection_ids": ["<collection-id>"]}`,
  }
}
