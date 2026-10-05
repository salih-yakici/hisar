import { k, translate as t } from "@/lib/i18n"

/** Başlangıç kılavuzu örnekleri. Model adı değil takma ad (CLAUDE.md kural 3). */
export const MODEL_ALIASES = [
  { alias: "strong", use: k("Genel amaçlı, en yetenekli model") },
  { alias: "medium", use: k("Hızlı ve ucuz; sınıflandırma, özet") },
  { alias: "embedding", use: k("Vektör gömme (1024 boyut)") },
  {
    alias: "assistant:dokuman-asistani",
    use: k("Doküman asistanı: dokümanlarında arar, kaynak numarasıyla cevap verir"),
  },
] as const

export const ASSISTANT_MODEL = "assistant:dokuman-asistani"

export function quickstartExamples(baseUrl: string) {
  const hello = JSON.stringify(t("Merhaba"))
  return {
    curl: `curl ${baseUrl}/chat/completions \\
  -H "Authorization: Bearer $HISAR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "model": "strong",
    "messages": [{"role": "user", "content": ${hello}}]
  }'`,
    python: `import os

from openai import OpenAI

client = OpenAI(base_url="${baseUrl}", api_key=os.environ["HISAR_API_KEY"])

yanit = client.chat.completions.create(
    model="strong",
    messages=[{"role": "user", "content": ${hello}}],
)
print(yanit.choices[0].message.content)`,
    typescript: `import OpenAI from "openai"

const client = new OpenAI({ baseURL: "${baseUrl}", apiKey: process.env.HISAR_API_KEY })

const yanit = await client.chat.completions.create({
  model: "strong",
  messages: [{ role: "user", content: ${hello} }],
})
console.log(yanit.choices[0].message.content)`,
    assistant: `curl ${baseUrl}/chat/completions \\
  -H "Authorization: Bearer $HISAR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "model": "${ASSISTANT_MODEL}",
    "messages": [{"role": "user", "content": ${JSON.stringify(t("Yıllık izin kaç gün?"))}}]
  }'
# ${t("Yanıtta metadata.sources: cevaptaki [1], [2] atıflarının dosya, bölüm ve sayfası.")}
# ${t("Aramayı belirli koleksiyonlarla sınırlamak için:")} "metadata": {"collection_ids": ["<collection-id>"]}`,
  }
}
