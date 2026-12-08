/** Vektör gömme örneği (MH): basit hâli tek metin, gelişmiş hâli toplu metin. */
import { translate } from "@/lib/i18n"

import { curlJson, pyClient, type Snippets, str, tsClient } from "./snippet"

const texts = () => [
  translate("Yıllık izin 14 gündür."),
  translate("Mesai 09.00'da başlar."),
  translate("Uzaktan çalışma haftada iki gündür."),
]

export function embeddingExample(base: string, model: string, batch = false): Snippets {
  const all = texts()
  const input = batch ? all : all[0]
  const pyInput = batch ? `[\n${all.map((s) => `        ${str(s)},`).join("\n")}\n    ]` : str(all[0])
  const tsInput = batch ? `[\n${all.map((s) => `    ${str(s)},`).join("\n")}\n  ]` : str(all[0])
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
