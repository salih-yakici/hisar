/** Vektör gömme örneği (MH): tek metinde `input` dizge, birden çok metinde dizi (toplu). */
import { translate } from "@/lib/i18n"

import { curlJson, pyClient, type Snippets, str, tsClient } from "./snippet"

/** Örnek metinler; hizmet kataloğu basit hâlde ilkini, gelişmiş hâlde hepsini verir. */
export const embeddingSamples = () => [
  translate("Yıllık izin 14 gündür."),
  translate("Mesai 09.00'da başlar."),
  translate("Uzaktan çalışma haftada iki gündür."),
]

export function embeddingExample(base: string, model: string, inputs: readonly string[]): Snippets {
  const [first = ""] = inputs
  const batch = inputs.length > 1
  const input = batch ? inputs : first
  const pyInput = batch ? `[\n${inputs.map((s) => `        ${str(s)},`).join("\n")}\n    ]` : str(first)
  const tsInput = batch ? `[\n${inputs.map((s) => `    ${str(s)},`).join("\n")}\n  ]` : str(first)
  return {
    curl: curlJson(base, "/embeddings", { model, input }),
    python: [
      pyClient(base),
      "yanit = client.embeddings.create(",
      `    model=${str(model)},`,
      `    input=${pyInput},`,
      ")",
      batch ? "for v in yanit.data:\n    print(v.index, len(v.embedding))" : "print(len(yanit.data[0].embedding))",
    ].join("\n"),
    typescript: [
      tsClient(base),
      "const yanit = await client.embeddings.create({",
      `  model: ${str(model)},`,
      `  input: ${tsInput},`,
      "})",
      batch
        ? "for (const v of yanit.data) console.log(v.index, v.embedding.length)"
        : "console.log(yanit.data[0].embedding.length)",
    ].join("\n"),
  }
}
