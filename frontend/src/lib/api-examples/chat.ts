/** Sohbet örneği (MH): düz model, asistan (`assistant:<ad>`) ve Playground "Kodu al" aynı üreticiden. Model: sunucunun
 * verdiği API adı (infra/models.toml, ADR-026), rol değil. */
import { translate } from "@/lib/i18n"
import type { SamplingParam } from "@/lib/models/sampling"

import { curlJson, pyClient, pyNumber, type Snippets, str, tsClient } from "./snippet"

/** Playground "Kodu al" hedefi (asistanın yayındaki adı). */
export type SnippetTarget = { kind: "assistant"; modelName: string }

export const ASSISTANT_MODEL = "assistant:document-assistant"

/** OpenAI SDK'larının doğrudan argüman olarak bildiği örnekleme adları; ötekiler (top_k, min_p …) SDK dışı. */
const OPENAI_NATIVE: ReadonlySet<string> = new Set(["top_p", "presence_penalty", "frequency_penalty"])

interface ChatOptions {
  model: string
  /** Kullanıcı iletisi; verilmezse "Merhaba". */
  message?: string
  /** Gelişmiş hâl: modelin şemasındaki parametreler önerilen değerleriyle. */
  sampling?: readonly SamplingParam[]
  /** Asistan yanıtındaki kaynakları (metadata.sources) yazdır. */
  sources?: boolean
}

export function chatExample(base: string, { model, message, sampling = [], sources = false }: ChatOptions): Snippets {
  const content = message ?? translate("Merhaba")
  const native = sampling.filter((p) => OPENAI_NATIVE.has(p.name))
  const other = sampling.filter((p) => !OPENAI_NATIVE.has(p.name))
  const body: Record<string, unknown> = { model, messages: [{ role: "user", content }] }
  for (const p of sampling) body[p.name] = p.default
  const sourcesNote = translate("Kaynaklar: cevaptaki [1], [2] atıflarının dosya, bölüm ve sayfası")

  const python = [
    pyClient(base),
    "yanit = client.chat.completions.create(",
    `    model=${str(model)},`,
    `    messages=[{"role": "user", "content": ${str(content)}}],`,
    ...native.map((p) => `    ${p.name}=${pyNumber(p.default, p.integer)},`),
    ...(other.length
      ? [
          `    extra_body={${other.map((p) => `${str(p.name)}: ${pyNumber(p.default, p.integer)}`).join(", ")}},  # ${translate("OpenAI dışı parametreler")}`,
        ]
      : []),
    ")",
    "print(yanit.choices[0].message.content)",
    ...(sources ? [`# ${sourcesNote}`, `print((yanit.model_extra or {}).get("metadata", {}).get("sources", []))`] : []),
  ].join("\n")

  // OpenAI dışı adlar ayrı değişkenden yayılır: nesne değişmezi olmadığı için fazla alan denetimi yapılmaz, SDK gövdeyi
  // olduğu gibi gönderir (S3; bastırma satırı yok)
  const typescript = [
    tsClient(base),
    ...(other.length
      ? [
          `// ${translate("OpenAI dışı parametreler; sunucu kabul eder")}`,
          `const vllm = { ${other.map((p) => `${p.name}: ${p.default}`).join(", ")} }`,
          "",
        ]
      : []),
    "const yanit = await client.chat.completions.create({",
    `  model: ${str(model)},`,
    `  messages: [{ role: "user", content: ${str(content)} }],`,
    ...native.map((p) => `  ${p.name}: ${p.default},`),
    ...(other.length ? ["  ...vllm,"] : []),
    "})",
    "console.log(yanit.choices[0].message.content)",
    ...(sources
      ? [
          `// ${sourcesNote}`,
          "console.log((yanit as unknown as { metadata?: { sources?: unknown[] } }).metadata?.sources)",
        ]
      : []),
  ].join("\n")

  return { curl: curlJson(base, "/chat/completions", body), python, typescript }
}
