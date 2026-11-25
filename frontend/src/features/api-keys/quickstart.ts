import { k, translate as t } from "@/lib/i18n"

/** Başlangıç kılavuzu: model adları sunucudan (infra/models.toml, ADR-026) — rol başına açıklama burada. */
/** Hızlı başlangıçta gösterilen model rolleri, sırasıyla. */
export const MODEL_ROLES = ["strong", "medium", "embedding"] as const
export const MODEL_USES = {
  strong: k("Genel amaçlı, en yetenekli model"),
  medium: k("Hızlı ve ucuz; sınıflandırma, özet"),
  embedding: k("Vektör gömme (1024 boyut)"),
} as const satisfies Record<(typeof MODEL_ROLES)[number], string>
export const ASSISTANT_USE = k("Doküman asistanı: dokümanlarında arar, kaynak numarasıyla cevap verir")

export const ASSISTANT_MODEL = "assistant:document-assistant"

/** `model`: güçlü modelin API adı (ör. hisar-qwen3.8-27b); yüklenene kadar yer tutucu. */
export function quickstartExamples(baseUrl: string, model: string) {
  const hello = JSON.stringify(t("Merhaba"))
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
    "messages": [{"role": "user", "content": ${JSON.stringify(t("Yıllık izin kaç gün?"))}}]
  }'
# ${t("Yanıtta metadata.sources: cevaptaki [1], [2] atıflarının dosya, bölüm ve sayfası.")}
# ${t("Aramayı belirli koleksiyonlarla sınırlamak için:")} "metadata": {"collection_ids": ["<collection-id>"]}`,
  }
}
