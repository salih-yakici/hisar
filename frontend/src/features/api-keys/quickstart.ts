/** Başlangıç kılavuzu örnekleri. Model adı değil takma ad (CLAUDE.md kural 3). */
export const MODEL_ALIASES = [
  { alias: "strong", use: "Genel amaçlı, en yetenekli model" },
  { alias: "medium", use: "Hızlı ve ucuz; sınıflandırma, özet" },
  { alias: "embedding", use: "Vektör gömme (1024 boyut)" },
] as const

export function quickstartExamples(baseUrl: string) {
  return {
    curl: `curl ${baseUrl}/chat/completions \\
  -H "Authorization: Bearer $HISAR_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "model": "strong",
    "messages": [{"role": "user", "content": "Merhaba"}]
  }'`,
    python: `import os

from openai import OpenAI

client = OpenAI(base_url="${baseUrl}", api_key=os.environ["HISAR_API_KEY"])

yanit = client.chat.completions.create(
    model="strong",
    messages=[{"role": "user", "content": "Merhaba"}],
)
print(yanit.choices[0].message.content)`,
    typescript: `import OpenAI from "openai"

const client = new OpenAI({ baseURL: "${baseUrl}", apiKey: process.env.HISAR_API_KEY })

const yanit = await client.chat.completions.create({
  model: "strong",
  messages: [{ role: "user", content: "Merhaba" }],
})
console.log(yanit.choices[0].message.content)`,
  }
}
